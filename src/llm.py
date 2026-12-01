"""Dil modeline istek gönderir. İki yer desteklenir:
- Ollama: model bu bilgisayarda çalışır, rapor bilgisayardan çıkmaz (ör. "llama3.1:8b").
- Groq: model bulutta çalışır, çok hızlıdır; rapor Groq'a gönderilir (ör. "groq:llama-3.1-8b-instant").

İstekler her yerde Ollama biçiminde kurulur; Groq için burada çevrilir. Böylece okuma, açıklama ve
doktor soruları kodu iki yerde de aynı kalır.
Groq anahtarı GROQ_API_KEY ortam değişkeninden ya da .streamlit/secrets.toml dosyasından okunur.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

OLLAMA_URL = "http://localhost:11434/api/chat"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_PREFIX = "groq:"
SECRETS = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
HEADERS = {"Content-Type": "application/json", "User-Agent": "ponte/1.0"}


class GroqError(urllib.error.URLError):
    """Groq'un döndürdüğü hata: HTTP kodu ve Groq'un kendi açıklaması."""
    def __init__(self, code, message):
        super().__init__(f"Groq hatası {code}: {message}")
        self.code = code


def is_cloud(model):
    return model.startswith(GROQ_PREFIX)


def groq_key():
    key = os.environ.get("GROQ_API_KEY", "")
    if not key:
        try:
            m = re.search(r'^\s*GROQ_API_KEY\s*=\s*"([^"]*)"', SECRETS.read_text(encoding="utf-8"), re.M)
            key = m.group(1) if m else ""
        except OSError:
            key = ""
    key = key.strip()
    return key if key.startswith("gsk_") else None


def groq_models():
    """Bu Groq hesabının kullanabildiği metin modellerinin adları."""
    req = urllib.request.Request("https://api.groq.com/openai/v1/models",
                                 headers=dict(HEADERS, Authorization=f"Bearer {groq_key()}"))
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read())["data"]
    skip = ("whisper", "tts", "guard", "playai", "orpheus", "prompt")
    return sorted(m["id"] for m in data if m.get("active", True) and not any(k in m["id"] for k in skip))


def ollama_running():
    try:
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=1).read()
        return True
    except Exception:
        return False


def chat(body, timeout=900):
    """İsteği gönderir, modelin cevap metnini döndürür."""
    if is_cloud(body["model"]):
        return _groq(body)
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode("utf-8"), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["message"]["content"]


def chat_stream(body, timeout=1200):
    """Cevabı parça parça verir. Groq zaten birkaç saniyede bitirdiği için orada tek parça gelir."""
    if is_cloud(body["model"]):
        yield _groq(body)
        return
    body = dict(body, stream=True)
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode("utf-8"), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for line in resp:
            if line.strip():
                chunk = json.loads(line)
                yield chunk.get("message", {}).get("content", "")
                if chunk.get("done"):
                    break


def _groq(body):
    key = groq_key()
    if not key:
        raise urllib.error.URLError("Groq API anahtarı bulunamadı (.streamlit/secrets.toml)")
    opts = body.get("options", {})
    messages = [dict(m) for m in body["messages"]]
    payload = {"model": body["model"][len(GROQ_PREFIX):], "temperature": opts.get("temperature", 0)}
    if body.get("format"):
        # Ollama'daki "format" (JSON şeması) yerine: JSON modu + şema talimatta
        messages[0]["content"] += ("\n\nAnswer ONLY with a JSON object that follows this JSON schema:\n"
                                   + json.dumps(body["format"], ensure_ascii=False))
        payload["response_format"] = {"type": "json_object"}
    reasoning = "gpt-oss" in payload["model"]
    if reasoning:
        # "düşünen" model: kısa düşünsün; düşünme de cevap uzunluğuna sayıldığı için sınırı genişlet
        payload["reasoning_effort"] = "low"
    if opts.get("num_predict"):
        payload["max_tokens"] = opts["num_predict"] + (1500 if reasoning else 0)
    payload["messages"] = messages
    data = json.dumps(payload).encode("utf-8")
    headers = dict(HEADERS, Authorization=f"Bearer {key}")
    for attempt in range(5):
        req = urllib.request.Request(GROQ_URL, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read())["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as err:
            text = err.read().decode("utf-8", "replace")
            if err.code == 429 and attempt < 4:          # ücretsiz kota: dakikalık sınır, biraz bekle
                time.sleep(min(float(err.headers.get("retry-after") or 5), 30) + 0.5)
                continue
            if err.code == 400 and "json_validate_failed" in text:
                # cevap uzunluk sınırında kesildi ya da JSON bozuk: yarım cevabı yine de döndür,
                # parse_sentences tamamlanmış cümleleri kurtarır
                try:
                    return json.loads(text)["error"].get("failed_generation", "")
                except (ValueError, KeyError):
                    return ""
            try:
                message = json.loads(text)["error"]["message"]
            except (ValueError, KeyError, TypeError):
                message = text[:300] or err.reason
            raise GroqError(err.code, message) from None
    raise urllib.error.URLError("Groq kotası doldu, biraz sonra tekrar deneyin")
