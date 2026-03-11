import os
# --- ALTERED SECTION: Added 'jsonify' to imports ---
# jsonify is what allows the backend to send data to the frontend without refreshing the page.
from flask import Flask, render_template, request, redirect, jsonify 
from werkzeug.utils import secure_filename
from ingest_engine import run_ingestion

UPLOAD_FOLDER = "documents"
ALLOWED_EXTENSIONS = {"pdf", "docx"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/", methods=["GET", "POST"])
def upload_file():
    if request.method == "POST":
        if "file" not in request.files:
            # --- ALTERED SECTION: Return JSON error instead of redirect ---
            return jsonify({"status": "error", "message": "No file part"})

        file = request.files["file"]

        if file.filename == "":
            # --- ALTERED SECTION: Return JSON error instead of redirect ---
            return jsonify({"status": "error", "message": "No selected file"})

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(filepath)

            # --- ALTERED SECTION: CAPTURING RETURN DATA ---
            # We now catch the dictionary returned by run_ingestion 
            # (which contains the chunk count and total rows).
            stats = run_ingestion(filepath)

            # --- ALTERED SECTION: RETURNING DATA TO THE UI ---
            # Instead of returning a plain string like "✅ File uploaded...", 
            # we send the 'stats' dictionary back as JSON.
            # Your awesome HTML interface will catch this and display the numbers.
            return jsonify(stats)

    return render_template("index.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)