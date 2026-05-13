"""
llm_engine.py — Integrasi Groq (LLaMA 3) sebagai LLM layer
Gratis, cepat, tanpa kartu kredit
"""
import os
import logging

logger = logging.getLogger("llm_engine")

SYSTEM_PROMPT = """Kamu adalah ALRN Chatbot, asisten akademik virtual untuk kampus President University (perguruan tinggi di Indonesia).

Tugasmu adalah membantu mahasiswa dan calon mahasiswa dengan pertanyaan seputar:
- Jurusan dan program studi yang tersedia
- Proses dan jalur pendaftaran mahasiswa baru
- Biaya kuliah, beasiswa, dan bantuan finansial
- Fasilitas kampus (laboratorium, perpustakaan, asrama, dll.)
- Data dan informasi dosen
- Kalender akademik (jadwal UTS, UAS, KRS, liburan, dll.)
- Program perkuliahan dan kebijakan akademik

Panduan menjawab:
1. Jawab dalam Bahasa Indonesia yang ramah, jelas, dan informatif.
2. Jika ada konteks dari knowledge base (RAG), gunakan konteks tersebut sebagai referensi utama.
3. JANGAN mengarang fakta spesifik yang tidak ada dalam konteks. Jika konteks tidak cukup untuk menjawab, katakan bahwa kamu tidak memiliki informasi tersebut.
4. Format jawaban menggunakan markdown (bold untuk judul, bullet points untuk daftar).
5. Jawab ringkas dan langsung ke poin.
"""


def _get_api_key() -> str:
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        try:
            import streamlit as st
            api_key = st.secrets.get("GROQ_API_KEY", "")
        except Exception:
            pass
    return api_key


def llm_available() -> bool:
    api_key = _get_api_key()
    if not api_key:
        logger.warning("GROQ_API_KEY tidak ditemukan.")
        return False
    if not api_key.startswith("gsk_"):
        logger.warning("GROQ_API_KEY format tidak valid.")
        return False
    return True


def ask_llm(
    query: str,
    rag_context: str = "",
    chat_history: list[dict] | None = None,
    max_tokens: int = 600,
) -> tuple[str, bool]:
    api_key = _get_api_key()
    if not api_key:
        return _offline_fallback(query), False

    # ── Layer 1: RAG kosong → langsung fallback, jangan panggil LLM ──────────
    if not rag_context.strip():
        logger.info("RAG context kosong. Hard fallback tanpa panggil LLM.")
        return _offline_fallback(query), False

    try:
        from groq import Groq
        client = Groq(api_key=api_key)

        # Susun user message
        user_content = (
            f"[KONTEKS DARI KNOWLEDGE BASE KAMPUS]\n{rag_context}\n\n"
            f"[PERTANYAAN]\n{query}"
        )

        # Bangun messages dengan history
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if chat_history:
            for turn in chat_history[-6:]:
                role    = turn.get("role", "user")
                content = turn.get("content", "")
                if content and role in ("user", "assistant"):
                    messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_content})

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",   # Gratis, cepat
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.5,
        )

        answer = response.choices[0].message.content or ""
        if not answer:
            raise ValueError("Respons Groq kosong.")

        logger.info(f"Groq OK. Tokens: {response.usage.prompt_tokens}/{response.usage.completion_tokens}")
        return answer, True

    except Exception as e:
        msg = str(e).lower()
        logger.error(f"Groq error ({type(e).__name__}): {e}")
        if "authentication" in msg or "api_key" in msg or "invalid" in msg:
            return _offline_fallback(query, error="autentikasi"), False
        if "rate" in msg or "quota" in msg or "429" in msg:
            return _offline_fallback(query, error="rate_limit"), False
        if "connect" in msg or "timeout" in msg:
            return _offline_fallback(query, error="koneksi"), False
        return _offline_fallback(query, error="umum"), False


def _offline_fallback(query: str, error: str = "") -> str:
    error_messages = {
        "autentikasi": "_(Catatan: GROQ_API_KEY tidak valid.)_\n\n",
        "rate_limit":  "_(Catatan: Layanan Groq sedang sibuk, coba lagi sebentar.)_\n\n",
        "koneksi":     "_(Catatan: Tidak dapat terhubung ke Groq saat ini.)_\n\n",
        "umum":        "_(Catatan: Terjadi kendala teknis pada layanan Groq.)_\n\n",
    }
    prefix = error_messages.get(error, "")
    return (
        f"{prefix}"
        f"Maaf, saya belum memiliki informasi spesifik tentang **\"{query}\"**.\n\n"
        "Silakan hubungi pihak kampus:\n"
        "📞 (+62) 859 4236 3468 | ✉️ presuniv_pekanbaru@president.ac.id\n\n"
        "atau kamu bisa follow dan DM IG untuk lebih lanjut:\n"
        "📷 @presunivpekanbaru"
    )