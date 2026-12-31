import base64, binascii, hashlib, hmac, os, secrets, sqlite3, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai
from google.genai import types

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
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, name TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'Student', language TEXT NOT NULL DEFAULT 'English',
            created_at TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE)''')
        conversation_columns = {row['name'] for row in c.execute('PRAGMA table_info(conversations)')}
        if 'user_id' not in conversation_columns:
            c.execute('ALTER TABLE conversations ADD COLUMN user_id INTEGER REFERENCES users(id)')
        c.execute('CREATE INDEX IF NOT EXISTS idx_conversations_user_updated ON conversations(user_id, updated_at DESC)')

init_db()

class ChatRequest(BaseModel):
    message: str = Field(default='', max_length=12000)
    image_data: str | None = Field(default=None, max_length=11_200_000)
    conversation_id: str | None = None
    language: str = 'English'

class ProfileUpdate(BaseModel):
    name: str = Field(default='Student', max_length=80)
    email: str = Field(min_length=3, max_length=254)
    level: str = Field(default='Student', max_length=80)
    language: str = Field(default='English', max_length=30)

class SignUpRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

SESSION_COOKIE = 'heyporo_session'
SESSION_SECONDS = 30 * 24 * 60 * 60

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=64)
    return f'{salt.hex()}${digest.hex()}'

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split('$', 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

def public_user(user_id: int):
    with db() as c:
        row = c.execute('SELECT id,name,email,level,language FROM users WHERE id=?', (user_id,)).fetchone()
    return dict(row) if row else None

def find_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    with db() as c:
        row = c.execute('''SELECT u.id,u.name,u.email,u.level,u.language
            FROM sessions s JOIN users u ON u.id=s.user_id
            WHERE s.token_hash=? AND s.expires_at>?''', (token_hash, now)).fetchone()
    return dict(row) if row else None

def require_user(request: Request):
    user = find_user(request)
    if not user:
        raise HTTPException(401, 'Please sign in to continue.')
    return user

def create_session(response: Response, user_id: int):
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    with db() as c:
        c.execute('INSERT INTO sessions(token_hash,user_id,expires_at,created_at) VALUES(?,?,?,?)',
                  (hashlib.sha256(token.encode('utf-8')).hexdigest(), user_id,
                   (now + timedelta(seconds=SESSION_SECONDS)).isoformat(), now.isoformat()))
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                        secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true', samesite='lax', path='/')

@app.get('/')
def home():
    return FileResponse(BASE / 'static' / 'index.html')

@app.get('/api/health')
def health():
    return {'ok': True, 'gemini_configured': bool(os.getenv('GEMINI_API_KEY'))}

@app.post('/api/auth/signup')
def signup(data: SignUpRequest, response: Response):
    name = data.name.strip()
    email = data.email.strip().lower()
    local, separator, domain = email.rpartition('@')
    if (not name or not separator or not local or '.' not in domain or
            domain.startswith('.') or domain.endswith('.') or any(char.isspace() for char in email)):
        raise HTTPException(400, 'Enter a valid name and email address.')
    now = datetime.now(timezone.utc).isoformat()
    try:
        with db() as c:
            is_first_user = c.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0
            cursor = c.execute('INSERT INTO users(email,password_hash,name,created_at) VALUES(?,?,?,?)',
                               (email, hash_password(data.password), name, now))
            user_id = cursor.lastrowid
            if is_first_user:
                c.execute('UPDATE conversations SET user_id=? WHERE user_id IS NULL', (user_id,))
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'An account with this email already exists.')
    create_session(response, user_id)
    return {'authenticated': True, 'user': public_user(user_id)}

@app.post('/api/auth/login')
def login(data: LoginRequest, response: Response):
    email = data.email.strip().lower()
    with db() as c:
        row = c.execute('SELECT id,password_hash FROM users WHERE email=?', (email,)).fetchone()
    if not row or not verify_password(data.password, row['password_hash']):
        raise HTTPException(401, 'Email or password is incorrect.')
    create_session(response, row['id'])
    return {'authenticated': True, 'user': public_user(row['id'])}

@app.get('/api/auth/me')
def auth_me(request: Request):
    user = find_user(request)
    return {'authenticated': bool(user), 'user': user}

@app.post('/api/auth/reset-password')
def reset_password(data: PasswordResetRequest, request: Request):
    if os.getenv('ALLOW_LOCAL_PASSWORD_RESET', 'false').lower() != 'true':
        raise HTTPException(403, 'Password reset is disabled. Set ALLOW_LOCAL_PASSWORD_RESET=true only for local development.')
    if any(request.headers.get(name) for name in ('forwarded', 'x-forwarded-for', 'x-real-ip', 'x-forwarded-host')):
        raise HTTPException(403, 'Password reset is unavailable through a proxy or tunnel.')
    client_host = request.client.host if request.client else ''
    if client_host not in {'127.0.0.1', '::1', 'localhost', 'testclient'}:
        raise HTTPException(403, 'Password reset is only available from this computer.')
    email = data.email.strip().lower()
    with db() as c:
        user = c.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()
        if not user:
            raise HTTPException(404, 'No account found with that email.')
        c.execute('UPDATE users SET password_hash=? WHERE id=?', (hash_password(data.password), user['id']))
        c.execute('DELETE FROM sessions WHERE user_id=?', (user['id'],))
    return {'password_reset': True}

@app.post('/api/auth/logout')
def logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
        with db() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?', (token_hash,))
    response.delete_cookie(SESSION_COOKIE, path='/', httponly=True, samesite='lax',
                           secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true')
    return {'logged_out': True}

@app.get('/api/profile')
def get_profile(user=Depends(require_user)):
    return user

@app.put('/api/profile')
def update_profile(data: ProfileUpdate, user=Depends(require_user)):
    email = data.email.strip().lower()
    local, separator, domain = email.rpartition('@')
    if (not separator or not local or '.' not in domain or domain.startswith('.') or domain.endswith('.')
            or any(char.isspace() for char in email)):
        raise HTTPException(400, 'Enter a valid email address.')
    with db() as c:
        try:
            c.execute('UPDATE users SET name=?, email=?, level=?, language=? WHERE id=?',
                      (data.name.strip() or 'Student', email, data.level, data.language, user['id']))
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'That email address is already used by another account.')
    return public_user(user['id'])

@app.get('/api/history')
def history(user=Depends(require_user)):
    with db() as c:
        rows = c.execute('SELECT id,title,created_at,updated_at FROM conversations WHERE user_id=? ORDER BY updated_at DESC',
                         (user['id'],)).fetchall()
        return [dict(r) for r in rows]

@app.get('/api/history/{conversation_id}')
def conversation(conversation_id: str, user=Depends(require_user)):
    with db() as c:
        exists = c.execute('SELECT id,title FROM conversations WHERE id=? AND user_id=?',
                           (conversation_id, user['id'])).fetchone()
        if not exists:
            raise HTTPException(404, 'Conversation not found')
        msgs = c.execute('SELECT role,content,created_at FROM messages WHERE conversation_id=? ORDER BY id', (conversation_id,)).fetchall()
        return {'conversation': dict(exists), 'messages': [dict(m) for m in msgs]}

@app.delete('/api/history/{conversation_id}')
def delete_conversation(conversation_id: str, user=Depends(require_user)):
    with db() as c:
        exists = c.execute('SELECT id FROM conversations WHERE id=? AND user_id=?',
                           (conversation_id, user['id'])).fetchone()
        if not exists:
            raise HTTPException(404, 'Conversation not found')
        c.execute('DELETE FROM messages WHERE conversation_id=?', (conversation_id,))
        c.execute('DELETE FROM conversations WHERE id=? AND user_id=?', (conversation_id, user['id']))
    return {'deleted': True}

def decode_image_data(image_data: str | None):
    if not image_data:
        return None
    try:
        header, encoded = image_data.split(',', 1)
        mime_type = header[5:].split(';', 1)[0]
        if not header.startswith('data:') or not header.endswith(';base64'):
            raise ValueError
        if mime_type not in {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}:
            raise HTTPException(415, 'Use a JPG, PNG, WebP, or GIF image.')
        image_bytes = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(400, 'The attached image could not be read.')
    if not image_bytes:
        raise HTTPException(400, 'The attached image is empty.')
    if len(image_bytes) > 8 * 1024 * 1024:
        raise HTTPException(413, 'The image must be 8 MB or smaller.')
    return image_bytes, mime_type

@app.post('/api/chat')
def chat(data: ChatRequest, user=Depends(require_user)):
    key = os.getenv('GEMINI_API_KEY')
    if not key:
        raise HTTPException(503, 'Gemini API key is missing. Add GEMINI_API_KEY to your .env file.')
    image = decode_image_data(data.image_data)
    student_message = data.message.strip()
    if not student_message and image is None:
        raise HTTPException(400, 'Write a question or attach an image.')
    prompt_question = student_message or 'Please read the attached image and answer the question shown.'
    history_message = student_message or 'Question from attached image'
    if image:
        history_message = f'{history_message} [Image attached]'
    now = datetime.now(timezone.utc).isoformat()
    cid = data.conversation_id or str(uuid.uuid4())
    with db() as c:
        if data.conversation_id:
            exists = c.execute('SELECT id FROM conversations WHERE id=? AND user_id=?',
                               (cid, user['id'])).fetchone()
            if not exists:
                raise HTTPException(404, 'Conversation not found')
        previous = c.execute('SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 12', (cid,)).fetchall()
        previous = list(reversed(previous))
    language = data.language or user['language'] or 'English'
    student_level = user['level'] or 'Student'
    history_text = '\n'.join([f"{m['role'].upper()}: {m['content']}" for m in previous])
    prompt = f'''You are HeyPoro, a patient, accurate, encouraging personal study tutor. Help with academic learning across school, college, university, engineering, mathematics, science, and programming. Explain concepts clearly, step by step, with examples when useful. If a question is ambiguous, state your assumption or ask one concise clarification. For calculations, show formulas, substitutions, units, and the final answer. Do not fabricate sources or claim certainty when unsure. Reply in {language} unless the user explicitly requests another language. Adapt explanations, examples, and vocabulary to the student's education level: {student_level}. Keep explanations useful and respectful; do not assume knowledge beyond that level.\n\nPrevious conversation:\n{history_text}\n\nSTUDENT: {prompt_question}\nWrite in clear, natural plain text. Do not use Markdown or LaTeX symbols such as **, ###, backticks, $, or \text. Write formulas with ordinary characters, for example: V = I × R.\nTutor response:'''
    try:
        client = genai.Client(api_key=key)
        contents = [prompt]
        if image:
            contents.append(types.Part.from_bytes(data=image[0], mime_type=image[1]))
        response = client.models.generate_content(model=os.getenv('GEMINI_MODEL', 'gemini-3.8-flash'), contents=contents)
        answer = response.text or 'I could not generate a text response. Please try again.'
    except Exception as e:
        raise HTTPException(502, f'Gemini request failed: {str(e)[:300]}')
    with db() as c:
        title = history_message.replace('\n', ' ')[:58]
        c.execute('INSERT OR IGNORE INTO conversations(id,title,created_at,updated_at,user_id) VALUES(?,?,?,?,?)',
                  (cid,title,now,now,user['id']))
        c.execute('INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)', (cid,'user',history_message,now))
        c.execute('INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)', (cid,'assistant',answer,datetime.now(timezone.utc).isoformat()))
        c.execute('UPDATE conversations SET updated_at=? WHERE id=?', (datetime.now(timezone.utc).isoformat(),cid))
    return {'conversation_id': cid, 'answer': answer}
