import os
from flask import Flask, request, jsonify, send_file, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename
from docx import Document
from PyPDF2 import PdfReader
from fpdf import FPDF
from deep_translator import GoogleTranslator

# -----------------------------
# Flask Init
# -----------------------------
app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "translated"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'txt', 'pdf', 'docx'}

# -----------------------------
# Supported languages
# -----------------------------
GOOGLE_SUPPORTED_LANGUAGES = {
    "af", "sq", "am", "ar", "hy", "az", "eu", "be", "bn", "bs", "bg", "ca", "ceb",
    "zh", "zh-CN", "zh-TW", "co", "hr", "cs", "da", "nl", "en", "eo", "et", "fi",
    "fr", "fy", "gl", "ka", "de", "el", "gu", "ht", "ha", "haw", "he", "hi", "hmn",
    "hu", "is", "ig", "id", "ga", "it", "ja", "jv", "kn", "kk", "km", "rw", "ko",
    "ku", "ky", "lo", "la", "lv", "lt", "lb", "mk", "mg", "ms", "ml", "mt", "mi",
    "mr", "mn", "my", "ne", "no", "ny", "or", "ps", "fa", "pl", "pt", "pa", "ro",
    "ru", "sm", "gd", "sr", "st", "sn", "sd", "si", "sk", "sl", "so", "es", "su",
    "sw", "sv", "tl", "tg", "ta", "tt", "te", "th", "tr", "tk", "uk", "ur", "ug",
    "uz", "vi", "cy", "xh", "yi", "yo", "zu"
}

# -----------------------------
# Helpers
# -----------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

def translate_text_chunked(text, src, dest, chunk_size=500):
    """Translate long text safely in chunks to avoid errors"""
    chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
    translated = ""
    for c in chunks:
        translated += GoogleTranslator(source=src, target=dest).translate(c) + " "
    return translated.strip()

# -----------------------------
# Routes
# -----------------------------
@app.route("/")
def home():
    return render_template("index.html")  # Put your index.html inside "templates" folder

# Text translation
@app.route("/translate_text", methods=["POST"])
def translate_text():
    try:
        data = request.json
        text = data.get("text")
        src = data.get("src")
        dest = data.get("dest")

        if not text or not src or not dest:
            return jsonify({"error": "Missing text or language"}), 400
        if src not in GOOGLE_SUPPORTED_LANGUAGES or dest not in GOOGLE_SUPPORTED_LANGUAGES:
            return jsonify({"error": "Invalid source or target language"}), 400

        translated = translate_text_chunked(text, src, dest)
        return jsonify({"source": text, "translation": translated})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# File translation
@app.route("/translate_file", methods=["POST"])
def translate_file():
    try:
        if "file" not in request.files or "src" not in request.form or "dest" not in request.form:
            return jsonify({"error": "Missing file or language"}), 400

        file = request.files["file"]
        src = request.form["src"]
        dest = request.form["dest"]

        if not allowed_file(file.filename):
            return jsonify({"error": "Invalid file type"}), 400
        if src not in GOOGLE_SUPPORTED_LANGUAGES or dest not in GOOGLE_SUPPORTED_LANGUAGES:
            return jsonify({"error": "Invalid source or target language"}), 400

        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)

        ext = filename.rsplit('.',1)[1].lower()
        translated_filename = f"{filename.rsplit('.',1)[0]}_translated.{ext}"
        output_path = os.path.join(OUTPUT_FOLDER, translated_filename)

        # TXT
        if ext == "txt":
            with open(filepath, "r", encoding="utf-8") as f:
                text = f.read()
            translated = translate_text_chunked(text, src, dest)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(translated)

        # DOCX
        elif ext == "docx":
            doc = Document(filepath)
            for para in doc.paragraphs:
                if para.text.strip():
                    para.text = translate_text_chunked(para.text, src, dest)
            doc.save(output_path)

        # PDF
        elif ext == "pdf":
            reader = PdfReader(filepath)
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()
            pdf.set_font("Arial", size=12)

            for page in reader.pages:
                text = page.extract_text() or ""
                if text.strip():
                    translated = translate_text_chunked(text, src, dest)
                    for line in translated.split("\n"):
                        pdf.multi_cell(0, 5, line)
            pdf.output(output_path)

        return send_file(output_path, as_attachment=True)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# -----------------------------
# Run Flask
# -----------------------------
if __name__ == "__main__":
    app.run(debug=True)
