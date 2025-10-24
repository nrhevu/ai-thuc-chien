# streamlit_ai_suite.py
# -*- coding: utf-8 -*-
"""
A single-file Streamlit app with 3 tabs:
1) Chat (Text)
2) Image Generation
3) Video Generation (Google Veo via LiteLLM-style Gemini passthrough)


Features:
- Sidebar inputs for API Key and Base URL(s)
- Model selection per tab
- Conversation history + reset (refresh)
- Image "Character Lock" for consistency across generations using history prompts
- Optional seed/size for images
- Video long-running job with polling + download & playback


Notes:
- The app is provider-agnostic but follows the user's examples.
- Chat & Images use the OpenAI Python SDK (`from openai import OpenAI`).
- Video uses direct HTTP calls with `x-goog-api-key` header, matching the sample Veo flow.
- You will fill in your own API key(s) and base URL(s).


Run:
    pip install streamlit openai requests
    streamlit run streamlit_ai_suite.py
"""


import base64
import io
import json
import os
import time
from pathlib import Path
from typing import List, Optional


import requests
import streamlit as st
from openai import OpenAI


APP_TITLE = "AI Studio: Chat · Image · Video"
DEFAULT_CORE_BASE_URL = "https://api.thucchien.ai"  # For Chat
DEFAULT_IMAGES_BASE_URL = "https://api.thucchien.ai/v1"  # For Images
DEFAULT_GEMINI_BASE_URL = "https://api.thucchien.ai/gemini/v1beta"  # For Veo video


# -----------------------------
# Helpers for session state
# -----------------------------


def _init_state():
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []  # chat for Text tab
    if "image_history" not in st.session_state:
        st.session_state.image_history = []  # gallery for Images tab
    if "image_chat" not in st.session_state:
        st.session_state.image_chat = []  # chat-style history for Images tab: dicts with role/content and optional images/caption




# -----------------------------
# Client factories
# -----------------------------


def build_openai_client(api_key: str, base_url: str) -> Optional[OpenAI]:
    """Create an OpenAI client for Chat & Images endpoints."""
    if not api_key or not base_url:
        return None
    try:
        return OpenAI(api_key=api_key, base_url=base_url)
    except Exception as e:
        st.error(f"Không tạo được client OpenAI: {e}")
        return None




# -----------------------------
# UI: Sidebar configuration
# -----------------------------


def sidebar_config():
    st.sidebar.header("⚙️ Cấu hình API")
    api_key = st.sidebar.text_input("API Key", type="password", placeholder="sk-…")


    st.sidebar.caption("Bạn có thể dùng **một** base URL cho tất cả, hoặc đặt riêng.")
    base_url_core = st.sidebar.text_input(
        "Base URL (Chat)", value=DEFAULT_CORE_BASE_URL
    )
    base_url_images = st.sidebar.text_input(
        "Base URL (Images)", value=DEFAULT_IMAGES_BASE_URL
    )
    base_url_gemini = st.sidebar.text_input(
        "Base URL (Gemini/Veo)", value=DEFAULT_GEMINI_BASE_URL
    )


    st.sidebar.divider()
    st.sidebar.header("💬 Thiết lập chung")
    reset_chat = st.sidebar.button("🔄 Reset hội thoại (Chat)")
    if reset_chat:
        st.session_state.chat_messages = []
        st.toast("Đã xoá lịch sử chat.")


    clear_images = st.sidebar.button("🧹 Xoá lịch sử ảnh")
    if clear_images:
        st.session_state.image_history = []
        st.session_state.image_chat = []
        st.toast("Đã xoá lịch sử ảnh & hội thoại ảnh.")


    return api_key, base_url_core, base_url_images, base_url_gemini




# -----------------------------
# Tab 1: Chat (Text)
# -----------------------------


def tab_chat(api_key: str, base_url_core: str):
    st.subheader("💬 Chat – Sinh văn bản")


    # Model & params
    with st.expander("Model & tham số", expanded=False):
        chat_model = st.selectbox(
            "Model chat",
            [
                "gemini-2.5-pro",
                "gemini-2.5-flash",
                "gpt-4o-mini",
                "gpt-4o",
                "o3-mini-high",
                "o4-mini",
                "claude-3.5-sonnet",  # nếu proxy hỗ trợ
            ],
            index=0,
        )
        custom_model = st.text_input("Hoặc nhập model tuỳ chỉnh", value="")
        if custom_model.strip():
            chat_model = custom_model.strip()
        temperature = st.slider("temperature", 0.0, 2.0, 0.7, 0.1)
        max_tokens = st.number_input("max_tokens", min_value=32, max_value=8192, value=1024, step=32)


    client = build_openai_client(api_key, base_url_core)


    # Show history
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])


    # Input
    user_input = st.chat_input("Nhập tin nhắn…")
    if user_input and client:
        st.session_state.chat_messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)


        # Call API (stream)
        with st.chat_message("assistant"):
            placeholder = st.empty()
            acc_text = ""
            try:
                stream = client.chat.completions.create(
                    model=chat_model,
                    messages=st.session_state.chat_messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True,
                )
                for chunk in stream:
                    delta = getattr(chunk.choices[0], "delta", None)
                    if delta and getattr(delta, "content", None):
                        acc_text += delta.content
                        placeholder.markdown(acc_text)
                if not acc_text:
                    # Fallback (non-stream)
                    resp = client.chat.completions.create(
                        model=chat_model,
                        messages=st.session_state.chat_messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    acc_text = resp.choices[0].message.content
                    placeholder.markdown(acc_text)
            except Exception as e:
                acc_text = f"❌ Lỗi gọi chat API: {e}"
                placeholder.error(acc_text)
            finally:
                st.session_state.chat_messages.append({"role": "assistant", "content": acc_text})




# -----------------------------
# Tab 2: Image Generation – Chat-Based
# -----------------------------


def tab_images(api_key: str, base_url_images: str):
    st.subheader("🖼️ Sinh ảnh dựa trên lịch sử chat")
    client_img = build_openai_client(api_key, base_url_images)


    # Model & params
    with st.expander("Model & tham số", expanded=False):
        image_model = st.selectbox(
            "Model ảnh",
            ["imagen-4", "sd3", "gpt-image-1"],
            index=0,
        )
        custom_image_model = st.text_input("Hoặc nhập model ảnh tuỳ chỉnh", value="")
        if custom_image_model.strip():
            image_model = custom_image_model.strip()
        num_images = st.slider("Số ảnh (n)", 1, 4, 2)
        size = st.selectbox("Kích thước", ["1024x1024", "768x1024", "1024x768", "512x512"], index=0)
        seed = st.text_input("Seed (tùy chọn)", value="")
        context_limit = st.slider("Giới hạn số message đưa vào ngữ cảnh", 2, 20, 8)
        relevance_only = st.checkbox("Chỉ giữ message (prompt/ảnh) liên quan", value=True,
                                     help="Nếu hội thoại quá dài, chỉ đưa các message gần đây và có từ khoá trùng với yêu cầu hiện tại.")


    # Show chat history
    for msg in st.session_state.image_chat:
        with st.chat_message(msg.get("role", "assistant")):
            if msg.get("content"):
                st.markdown(msg["content"])
            if msg.get("images"):
                for i, b64 in enumerate(msg["images"]):
                    try:
                        st.image(base64.b64decode(b64), caption=(msg.get("caption") or f"Image #{i+1}"))
                    except Exception:
                        st.write("(Không hiển thị được ảnh)")


    # User input
    user_input = st.chat_input("Nhập yêu cầu ảnh…")


    def _build_history_context(current_text: str) -> str:
        # Collect relevant previous items (user prompts and assistant image captions)
        msgs = st.session_state.image_chat
        terms = {w for w in current_text.lower().split() if len(w) >= 3}
        selected = []
        for m in reversed(msgs):
            if len(selected) >= context_limit:
                break
            text_piece = (m.get("caption") or m.get("content") or "").strip()
            if not text_piece:
                continue
            if not relevance_only:
                selected.append(text_piece)
            else:
                tokens = set([w for w in text_piece.lower().split() if len(w) >= 3])
                if terms & tokens:
                    selected.append(text_piece)
        selected = list(reversed(selected))
        if not selected:
            return ""
        bullets = "\n".join(f"- {s[:280]}" for s in selected)
        return "[RELEVANT HISTORY]\n" + bullets + "\n\n"


    if user_input and client_img:
        # Append user message to chat first
        st.session_state.image_chat.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)


        # Build final prompt from history context + current request
        history_summary = _build_history_context(user_input)
        final_prompt = f"{history_summary}[CURRENT REQUEST]\n{user_input}"


        with st.chat_message("assistant"):
            st.info("Final prompt gửi tới model:\n\n" + final_prompt)
            with st.spinner("Đang tạo ảnh…"):
                try:
                    kwargs = {"model": image_model, "prompt": final_prompt, "n": num_images}
                    if size:
                        kwargs["size"] = size
                    if seed.strip():
                        try:
                            kwargs["seed"] = int(seed.strip())
                        except:
                            kwargs["seed"] = seed.strip()
                    resp = client_img.images.generate(**kwargs)


                    out_dir = Path("generated_images")
                    out_dir.mkdir(exist_ok=True)
                    b64_list = []
                    for i, image_obj in enumerate(getattr(resp, "data", []) or []):
                        b64_data = getattr(image_obj, "b64_json", None)
                        if not b64_data:
                            continue
                        b64_list.append(b64_data)
                        img_bytes = base64.b64decode(b64_data)
                        save_path = out_dir / f"img_{int(time.time())}_{i+1}.png"
                        with open(save_path, "wb") as f:
                            f.write(img_bytes)
                        st.image(img_bytes, caption=f"Saved → {save_path}")
                        st.session_state.image_history.append({
                            "prompt": final_prompt,
                            "b64": b64_data,
                            "path": str(save_path),
                        })
                    if b64_list:
                        st.session_state.image_chat.append({
                            "role": "assistant",
                            "content": "",
                            "images": b64_list,
                            "caption": final_prompt,
                        })
                    else:
                        st.warning("Không nhận được dữ liệu ảnh từ API.")
                except Exception as e:
                    st.error(f"❌ Lỗi tạo ảnh: {e}")


    # Optional: compact gallery below
    if st.session_state.image_history:
        with st.expander("Bộ sưu tập ảnh đã tạo", expanded=False):
            cols = st.columns(4)
            for i, item in enumerate(reversed(st.session_state.image_history)):
                with cols[i % 4]:
                    try:
                        st.image(base64.b64decode(item["b64"]), caption=item.get("prompt", "")[:40] + "…")
                    except Exception:
                        if item.get("path"):
                            st.image(item["path"], caption=item.get("prompt", "")[:40] + "…")


# -----------------------------
# Tab 3: Video Generation (Veo via Gemini passthrough)
# -----------------------------


class VeoVideoGenerator:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }


    def start_job(self, prompt: str) -> Optional[str]:
        url = f"{self.base_url}/models/veo-3.0-generate-preview:predictLongRunning"
        payload = {"instances": [{"prompt": prompt}]}
        r = requests.post(url, headers=self.headers, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        return data.get("name")


    def poll_until_done(self, operation_name: str, max_wait: int = 600) -> Optional[str]:
        start = time.time()
        poll_interval = 10.0
        op_url = f"{self.base_url}/{operation_name}"
        while time.time() - start < max_wait:
            r = requests.get(op_url, headers=self.headers, timeout=60)
            r.raise_for_status()
            data = r.json()
            if data.get("error"):
                raise RuntimeError(json.dumps(data["error"]))
            if data.get("done"):
                try:
                    return data["response"]["generateVideoResponse"]["generatedSamples"][0]["video"]["uri"]
                except Exception as e:
                    raise RuntimeError(f"Không trích xuất được video URI: {e}\nPhản hồi: {json.dumps(data, indent=2)}")
            time.sleep(poll_interval)
            poll_interval = min(poll_interval * 1.2, 30.0)
        return None


    def download(self, video_uri: str, filename: str) -> str:
        # Convert Google URI to proxy download URL
        if video_uri.startswith("https://generativelanguage.googleapis.com/"):
            relative = video_uri.replace("https://generativelanguage.googleapis.com/", "")
        else:
            relative = video_uri
        base_path = self.base_url
        if base_path.endswith("/v1beta"):
            base_path = base_path.replace("/v1beta", "/download")
        else:
            base_path = base_path + "/download"
        url = f"{base_path}/{relative}"
        with requests.get(url, headers=self.headers, stream=True, allow_redirects=True, timeout=600) as r:
            r.raise_for_status()
            with open(filename, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        return filename




def tab_video(api_key: str, base_url_gemini: str):
    st.subheader("🎬 Sinh video (Veo · Gemini passthrough)")


    with st.expander("Thiết lập Video", expanded=False):
        veo_model = st.text_input("Model video (tham khảo)", value="veo-3.0-generate-preview")
        max_wait = st.slider("Thời gian chờ tối đa (giây)", 60, 1800, 600, step=30)


    prompt = st.text_area(
        "Prompt video",
        placeholder="Ví dụ: A cat playing with a ball of yarn in a sunny garden",
        height=120,
    )
    gen = st.button("🎞️ Generate Video")


    if gen:
        if not api_key or not base_url_gemini:
            st.error("Thiếu API Key hoặc Base URL Gemini.")
            return
        if not prompt.strip():
            st.warning("Hãy nhập prompt.")
            return


        vg = VeoVideoGenerator(base_url=base_url_gemini, api_key=api_key)
        with st.status("Bắt đầu tạo video…", expanded=True) as status:
            try:
                st.write("Gửi yêu cầu khởi tạo…")
                op_name = vg.start_job(prompt.strip())
                st.write(f"Operation: `{op_name}`")


                st.write("Đang chờ hoàn tất…")
                video_uri = vg.poll_until_done(op_name, max_wait=max_wait)
                if not video_uri:
                    st.error("Hết thời gian chờ mà chưa có kết quả.")
                    return
                st.write(f"Video URI: {video_uri}")


                out_dir = Path("generated_videos")
                out_dir.mkdir(exist_ok=True)
                fname = out_dir / f"veo_{int(time.time())}.mp4"
                st.write("Đang tải xuống…")
                saved = vg.download(video_uri, str(fname))
                st.success("Hoàn tất!")
            except Exception as e:
                st.error(f"❌ Lỗi video: {e}")
                return


        st.video(str(saved))
        st.download_button("⬇️ Tải video", data=open(saved, "rb").read(), file_name=Path(saved).name)




# -----------------------------
# Tab 4: Speech TTS
# -----------------------------


def tab_speech(api_key: str, base_url_core: str):
    st.subheader("🔊 Sinh giọng nói (Speech TTS)")


    with st.expander("Model & Voice", expanded=False):
        tts_model = st.selectbox(
            "Model TTS",
            [
                "gemini-2.5-flash-preview-tts",
                "gpt-4o-mini-tts",
            ],
            index=0,
        )
        custom_tts = st.text_input("Hoặc model tuỳ chỉnh", value="")
        if custom_tts.strip():
            tts_model = custom_tts.strip()
        voice = st.text_input("Voice", value="Charon", help="Nhập tên voice theo provider hỗ trợ, ví dụ: Charon / Alloy / Verse…")
        audio_format = st.selectbox("Định dạng", ["mp3", "wav", "ogg"], index=0)


    text = st.text_area(
        "Nội dung cần đọc",
        placeholder="Hôm nay là một ngày đẹp trời để lập trình.",
        height=120,
    )
    gen = st.button("🔈 Generate Speech")


    if gen:
        client = build_openai_client(api_key, base_url_core)
        if not client:
            st.error("Thiếu API Key hoặc Base URL (Chat) để gọi TTS.")
            return
        if not text.strip():
            st.warning("Hãy nhập nội dung cần đọc.")
            return


        out_dir = Path("generated_audio")
        out_dir.mkdir(exist_ok=True)
        fname = out_dir / f"speech_{int(time.time())}.{audio_format}"


        try:
            # Cách 1: theo ví dụ của bạn
            resp = client.audio.speech.create(
                model=tts_model,
                voice=voice,
                input=text,
            )
            # Nhiều proxy hỗ trợ stream_to_file trực tiếp
            try:
                resp.stream_to_file(fname)
            except Exception:
                # Thử fallback nếu SDK khác nhau
                content = getattr(resp, "content", None)
                if content is None:
                    raise
                Path(fname).write_bytes(content)


            st.success(f"Đã tạo file: {fname}")
            st.audio(str(fname))
            st.download_button("⬇️ Tải audio", data=open(fname, "rb").read(), file_name=fname.name)
        except Exception as e:
            st.error(f"❌ Lỗi TTS: {e}")




# -----------------------------
# Main app
# -----------------------------


def main():
    st.set_page_config(page_title=APP_TITLE, page_icon="✨", layout="wide")
    _init_state()


    st.title(APP_TITLE)
    st.caption("Một file duy nhất · Model chọn tự do · Lịch sử & Refresh")


    api_key, base_url_core, base_url_images, base_url_gemini = sidebar_config()


    tabs = st.tabs(["💬 Chat", "🖼️ Ảnh", "🎬 Video", "🔊 Speech"])
    with tabs[0]:
        tab_chat(api_key, base_url_core)
    with tabs[1]:
        tab_images(api_key, base_url_images)
    with tabs[2]:
        tab_video(api_key, base_url_gemini)
    with tabs[3]:
        tab_speech(api_key, base_url_core)




if __name__ == "__main__":
    main()



