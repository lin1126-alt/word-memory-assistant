"""Windows 语音合成与播放。

踩过的坑：
    1) 异步 Speak(flags=1) 返回后主线程立刻恢复，音频流启动与 Tk 消息泵抢资源，
       实际播放时开头会被吞掉。合成出的 wav 本身是完整的（已验证），问题在播放链路。
    2) 改成同步 Speak 后仍然吞。再在正文前插一次 Speak(" ") 做缓冲，
       反而让正文每次都成为"冷启动"，吞得更彻底。

最终方案：把合成与播放彻底拆开。
    合成：SpFileStream 把文本写成 wav，并在文件头补 250ms 静音，
          这样即便音频设备有启动延迟，被吞掉的也只是静音。
    播放：winsound.PlaySound 直接播 wav 文件，完全不经过 SAPI 的音频流。

    合成结果按文本哈希缓存，同一个单词第二次点击零延迟。
"""

import hashlib
import os
import queue
import tempfile
import threading
import time
import wave

import winsound

PAD_MS = 250        # 前导静音长度，用来吸收音频设备启动延迟
RATE = -1           # 稍慢，背单词听得清
CACHE_DAYS = 7


class Speaker:

    def __init__(self):
        self._dir = os.path.join(tempfile.gettempdir(), "wordapp_tts")
        try:
            os.makedirs(self._dir, exist_ok=True)
        except OSError:
            self._dir = tempfile.gettempdir()

        self._queue = queue.Queue(maxsize=1)
        self._available = None      # None 未知 / True 可用 / False 不可用
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="tts-worker")
        self._thread.start()

    # ------------------------------------------------------------------ 线程

    def _run(self):
        import pythoncom
        pythoncom.CoInitialize()

        voice = None
        try:
            import win32com.client
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voice.Rate = RATE
            voice = self._pick_english(voice)
            self._available = True
        except Exception:
            self._available = False

        self._clean_cache()

        while True:
            text = self._queue.get()
            if text is None:
                break
            if voice is None:
                continue
            path = self._prepare(voice, text)
            if path:
                try:
                    # 同步播放，播完才返回；只占这一个工作线程，不影响界面
                    winsound.PlaySound(path, winsound.SND_FILENAME)
                except Exception:
                    self._available = False

        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass

    @staticmethod
    def _pick_english(voice):
        try:
            tokens = voice.GetVoices()
            for i in range(tokens.Count):
                token = tokens.Item(i)
                desc = token.GetDescription()
                if "English" in desc or "Zira" in desc or "David" in desc:
                    voice.Voice = token
                    break
        except Exception:
            pass
        return voice

    # ------------------------------------------------------------------ 合成

    def _path_for(self, text):
        key = hashlib.md5(text.encode("utf-8")).hexdigest()[:16]
        return os.path.join(self._dir, key + ".wav")

    def _prepare(self, voice, text):
        """返回可直接播放的 wav 路径，失败返回 None。"""
        final = self._path_for(text)
        if os.path.exists(final) and os.path.getsize(final) > 2000:
            return final

        raw = final + ".raw"
        stream = None
        try:
            import win32com.client
            stream = win32com.client.Dispatch("SAPI.SpFileStream")
            stream.Open(raw, 3, False)      # 3 = SSFMCreateForWrite
            voice.AudioOutputStream = stream
            voice.Speak(text, 0)            # 同步合成
        except Exception:
            return None
        finally:
            if stream is not None:
                try:
                    stream.Close()
                except Exception:
                    pass

        try:
            self._pad(raw, final, PAD_MS)
            return final
        except Exception:
            # 补静音失败就直接用原始文件：声音完整，只是少了缓冲
            try:
                os.replace(raw, final)
                return final
            except OSError:
                return None
        finally:
            if os.path.exists(raw):
                try:
                    os.remove(raw)
                except OSError:
                    pass

    @staticmethod
    def _pad(src, dst, pad_ms):
        """在 wav 头部补一段静音。"""
        with wave.open(src, "rb") as f:
            params = f.getparams()
            frames = f.readframes(f.getnframes())

        one_frame = params.sampwidth * params.nchannels
        pad_frames = int(params.framerate * pad_ms / 1000.0)
        silence = b"\x00" * (pad_frames * one_frame)

        with wave.open(dst, "wb") as f:
            f.setparams(params)
            f.writeframes(silence + frames)

    def _clean_cache(self):
        deadline = time.time() - CACHE_DAYS * 86400
        try:
            for name in os.listdir(self._dir):
                path = os.path.join(self._dir, name)
                try:
                    if os.path.getmtime(path) < deadline:
                        os.remove(path)
                except OSError:
                    pass
        except OSError:
            pass

    # ------------------------------------------------------------------ 接口

    @property
    def available(self):
        return self._available is not False

    def say(self, text):
        """请求朗读，立即返回；旧的未播请求会被丢弃。"""
        text = (text or "").strip()
        if not text:
            return False
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        try:
            self._queue.put_nowait(text)
        except queue.Full:
            pass
        return self._available is not False

    def warmup(self):
        """线程启动即建好对象，无需额外预热（保留接口）。"""
        return None

    def stop(self):
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def shutdown(self):
        self.stop()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
