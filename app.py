from flask import Flask, request, jsonify, render_template_string
import pdfplumber
import requests
import os
from dotenv import load_dotenv

# Charger la clé API
load_dotenv()

app = Flask(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL = "openai/gpt-oss-120b"
API_URL = "https://api.groq.com/openai/v1/chat/completions"

cv_text = ""


# === Fonction d’appel à l’API GROQ ===
def query_groq(prompt):
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.5
    }
    response = requests.post(API_URL, headers=headers, json=payload)
    if response.status_code == 200:
        return response.json()["choices"][0]["message"]["content"]
    else:
        return f"Erreur API: {response.text}"


# === Page principale ===
@app.route("/")
def index():
    html_page = """
    <!doctype html>
    <html lang="fr">
    <head>
      <meta charset="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>CV Chatbot</title>

      <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/dompurify@3.0.6/dist/purify.min.js"></script>

      <style>
        :root {
          --bg:#f5f7fb; --card:#fff; --text:#1f2532; --muted:#6b7280;
          --primary:#4f46e5; --user:#eaf0ff; --bot:#f8fafc;
          --radius:14px; --shadow:0 6px 24px rgba(0,0,0,.06);
        }
        body{background:var(--bg);font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:var(--text);margin:0;}
        .container{max-width:820px;margin:48px auto;padding:0 16px;}
        .card{background:var(--card);border-radius:20px;box-shadow:var(--shadow);padding:28px;}
        h1{display:flex;gap:10px;align-items:center;margin:0 0 18px 0;font-size:26px;}
        .subtitle{color:var(--muted);margin:0 0 18px 0}
        .uploader{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:16px}
        #status{font-size:14px;color:var(--primary)}
        .chat{border:1px solid #eef0f4;border-radius:18px;padding:16px;height:440px;overflow:auto;background:linear-gradient(#fff, #fff) padding-box, linear-gradient(180deg, #ffffff 0, #f7f9ff 100%) border-box;}
        .msg{max-width:80%;padding:12px 14px;border-radius:14px;margin:12px 0;line-height:1.45}
        .msg.user{margin-left:auto;background:var(--user);border-top-right-radius:6px}
        .msg.bot{margin-right:auto;background:var(--bot);border-top-left-radius:6px}
        .msg .role{font-size:12px;color:var(--muted);margin-bottom:6px}
        .msg :is(h1,h2,h3){margin:.3em 0}
        .msg ul{margin:.4em 0 .6em 1.1em}
        .msg p{margin:.4em 0}
        .inputbar{display:flex;gap:10px;margin-top:14px}
        .inputbar input{flex:1;border:1px solid #e5e7eb;border-radius:12px;padding:12px 14px;font-size:15px}
        .btn{background:var(--primary);color:#fff;border:none;border-radius:12px;padding:12px 16px;font-weight:600;cursor:pointer}
        .btn:disabled{opacity:.6;cursor:not-allowed}
        .tip{font-size:12px;color:var(--muted);margin-top:8px}
      </style>
    </head>
    <body>
      <div class="container">
        <div class="card">
          <h1>🤖 CV Chatbot</h1>
          <p class="subtitle">Charge un CV PDF puis pose tes questions. Les réponses s’affichent joliment en Markdown.</p>

          <div class="uploader">
            <input type="file" id="cv" accept="application/pdf">
            <button class="btn" id="uploadBtn">Uploader le CV</button>
            <span id="status"></span>
          </div>

          <div id="chat" class="chat"></div>

          <div class="inputbar">
            <input id="message" placeholder="Ex. Résume mon profil en 5 puces…">
            <button class="btn" id="sendBtn">Envoyer</button>
          </div>
          <div class="tip">Astuce : demande “format tableau” pour des compétences en colonnes, etc.</div>
        </div>
      </div>

      <script>
        const chat = document.getElementById('chat');
        const statusEl = document.getElementById('status');
        const uploadBtn = document.getElementById('uploadBtn');
        const sendBtn = document.getElementById('sendBtn');

        function addMessage(role, markdown) {
          const html = DOMPurify.sanitize(marked.parse(markdown));
          const wrapper = document.createElement('div');
          wrapper.className = `msg ${role}`;
          wrapper.innerHTML = `<div class="role">${role === 'user' ? 'Vous' : 'Assistant'}</div>${html}`;
          chat.appendChild(wrapper);
          chat.scrollTop = chat.scrollHeight;
        }

        uploadBtn.onclick = async () => {
          const file = document.getElementById('cv').files[0];
          if (!file) return alert('Sélectionne un PDF.');
          const fd = new FormData(); fd.append('cv', file);
          statusEl.textContent = 'Envoi…';
          try {
            const res = await fetch('/upload', { method: 'POST', body: fd });
            const data = await res.json();
            statusEl.textContent = data.message || 'Fait.';
            if (data.status === 'success') {
              addMessage('bot', '✅ CV chargé. Pose ta question !');
            } else {
              addMessage('bot', `❌ ${data.message}`);
            }
          } catch (e) {
            statusEl.textContent = 'Erreur d’upload.';
            addMessage('bot', '❌ Une erreur est survenue lors de l’upload.');
          }
        };

        sendBtn.onclick = async () => {
          const message = document.getElementById('message').value.trim();
          if (!message) return;
          addMessage('user', message);
          document.getElementById('message').value = '';
          sendBtn.disabled = true;
          try {
            const res = await fetch('/chat', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ message })
            });
            const data = await res.json();
            addMessage('bot', data.response || 'Aucune réponse.');
          } catch (e) {
            addMessage('bot', '❌ Erreur côté serveur.');
          } finally {
            sendBtn.disabled = false;
          }
        };
      </script>
    </body>
    </html>
    """
    return render_template_string(html_page)


# === Upload du CV ===
@app.route("/upload", methods=["POST"])
def upload_cv():
    global cv_text
    file = request.files.get("cv")
    if not file or not file.filename.endswith(".pdf"):
        return jsonify({"status": "error", "message": "Veuillez envoyer un fichier PDF."})

    try:
        with pdfplumber.open(file) as pdf:
            cv_text = "\n".join([page.extract_text() or "" for page in pdf.pages])
        return jsonify({"status": "success", "message": "CV uploadé avec succès ✅"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})


@app.route("/chat", methods=["POST"])
def chat():
    global cv_text
    if not cv_text:
        return jsonify({"response": "⚠️ Veuillez d’abord uploader un CV."})

    user_message = request.json.get("message", "")

    prompt = f"""
You are a professional HR assistant that analyzes CVs and always answers in the **same language** as the question.

# CV content:
---
{cv_text}
---

# User question:
"{user_message}"

# Instructions:
- Detect automatically whether the user's message is in **English** or **French**.
- Respond in **the same language** as the question.
- Answer naturally and fluently (e.g.:
  - French: "Son nom complet est Safa Ayari."
  - English: "Her full name is Safa Ayari.")
- Do NOT start with "Answer to the question" or similar headers.
- Keep answers short, clear, and professional.
- Use **Markdown** for light formatting (bold, bullet points, etc.) if useful.
- Base everything strictly on the CV information. If something is missing, say so politely.

# Response:
"""

    bot_response = query_groq(prompt)
    return jsonify({"response": bot_response})




if __name__ == "__main__":
    print("✅ Serveur Flask en ligne sur : http://127.0.0.1:5000")
    app.run(debug=True, use_reloader=False)
