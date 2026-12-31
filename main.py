import os, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai

BASE = Path(__file__).parent
load_dotenv(BASE / '.env')
DB = BASE / 'heyporo.db'
app = FastAPI(title='HeyPoro API', version='1.0.0')
app.mount('/static', StaticFiles(directory=BASE / 'static'), name='static')


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS profile (
            id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL DEFAULT 'Student',
            email TEXT NOT NULL DEFAULT '', level TEXT NOT NULL DEFAULT 'Student',
            language TEXT NOT NULL DEFAULT 'English')''')
        c.execute("INSERT OR IGNORE INTO profile(id) VALUES(1)")
        c.execute('''CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL,
            role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(conversation_id) REFERENCES conversations(id))''')

init_db()

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: str | None = None
    language: str = 'English'

class ProfileUpdate(BaseModel):
    name: str = Field(default='Student', max_length=80)
    email: str = Field(default='', max_length=160)
    level: str = Field(default='Student', max_length=80)
    language: str = Field(default='English', max_length=30)

@app.get('/')
def home():
    return FileResponse(BASE / 'static' / 'index.html')

@app.get('/api/health')
def health():
    return {'ok': True, 'gemini_configured': bool(os.getenv('GEMINI_API_KEY'))}

@app.get('/api/profile')
def get_profile():
    with db() as c:
        return dict(c.execute('SELECT * FROM profile WHERE id=1').fetchone())

@app.put('/api/profile')
def update_profile(data: ProfileUpdate):
    with db() as c:
        c.execute('UPDATE profile SET name=?, email=?, level=?, language=? WHERE id=1',
                  (data.name, data.email, data.level, data.language))
    return get_profile()

@app.get('/api/history')
def history():
    with db() as c:
        rows = c.execute('SELECT id,title,created_at,updated_at FROM conversations ORDER BY updated_at DESC').fetchall()
        return [dict(r) for r in rows]

@app.get('/api/history/{conversation_id}')
def conversation(conversation_id: str):
    with db() as c:
        exists = c.execute('SELECT id,title FROM conversations WHERE id=?', (conversation_id,)).fetchone()
        if not exists:
            raise HTTPException(404, 'Conversation not found')
        msgs = c.execute('SELECT role,content,created_at FROM messages WHERE conversation_id=? ORDER BY id', (conversation_id,)).fetchall()
        return {'conversation': dict(exists), 'messages': [dict(m) for m in msgs]}

@app.delete('/api/history/{conversation_id}')
def delete_conversation(conversation_id: str):
    with db() as c:
        c.execute('DELETE FROM messages WHERE conversation_id=?', (conversation_id,))
        c.execute('DELETE FROM conversations WHERE id=?', (conversation_id,))
    return {'deleted': True}

@app.post('/api/chat')
def chat(data: ChatRequest):
    key = os.getenv('GEMINI_API_KEY')
    if not key:
        raise HTTPException(503, 'Gemini API key is missing. Add GEMINI_API_KEY to your .env file.')
    now = datetime.now(timezone.utc).isoformat()
    cid = data.conversation_id or str(uuid.uuid4())
    with db() as c:
        existing = c.execute('SELECT id FROM conversations WHERE id=?', (cid,)).fetchone()
        if not existing:
            title = data.message.strip().replace('\n', ' ')[:58]
            c.execute('INSERT INTO conversations(id,title,created_at,updated_at) VALUES(?,?,?,?)', (cid,title,now,now))
        previous = c.execute('SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 12', (cid,)).fetchall()
        previous = list(reversed(previous))
    language = data.language or 'English'
    history_text = '\n'.join([f"{m['role'].upper()}: {m['content']}" for m in previous])
    prompt = f'''You are HeyPoro, a patient, accurate, encouraging personal study tutor. Help with academic learning across school, college, university, engineering, mathematics, science, and programming. Explain concepts clearly, step by step, with examples when useful. If a question is ambiguous, state your assumption or ask one concise clarification. For calculations, show formulas, substitutions, units, and the final answer. Do not fabricate sources or claim certainty when unsure. Reply in {language} unless the user explicitly requests another language.\n\nPrevious conversation:\n{history_text}\n\nSTUDENT: {data.message}\nWrite in clear, natural plain text. Do not use Markdown or LaTeX symbols such as **, ###, backticks, $, or \text. Write formulas with ordinary characters, for example: V = I × R.\nTutor response:'''
    try:
        client = genai.Client(api_key=key)
        response = client.models.generate_content(model=os.getenv('GEMINI_MODEL', 'gemini-3.8-flash'), contents=prompt)
        answer = response.text or 'I could not generate a text response. Please try again.'
    except Exception as e:
        raise HTTPException(502, f'Gemini request failed: {str(e)[:300]}')
    with db() as c:
        c.execute('INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)', (cid,'user',data.message,now))
        c.execute('INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)', (cid,'assistant',answer,datetime.now(timezone.utc).isoformat()))
        c.execute('UPDATE conversations SET updated_at=? WHERE id=?', (datetime.now(timezone.utc).isoformat(),cid))
    return {'conversation_id': cid, 'answer': answer}
