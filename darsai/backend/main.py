import asyncio
import hashlib
import hmac
import json
import uuid
from pathlib import Path
from typing import Literal
import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .settings import Settings
from .state import State
from .retrieval import Repository
from .text import normalize
from .tutor import generate, validate_sections, references
from .middleware import BodyLimit
from .auth import Accounts


class TutorRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1800)
    book_id: str = Field(min_length=1, max_length=80, pattern=r'^[a-zA-Z0-9_-]+$')
    chapter: str | None = Field(None, max_length=250)
    mode: Literal['ask', 'teach', 'summary', 'exam', 'solve'] = 'ask'
    level: Literal['simple', 'standard', 'advanced'] = 'standard'


class QuizRequest(TutorRequest):
    kind: Literal['mcq', 'descriptive'] = 'mcq'


class GradeRequest(BaseModel):
    answers: list[str] = Field(min_length=1, max_length=5)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=160, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


def create_app(settings=None, repository=None):
    s = settings or Settings()
    state = State(s.state_path)
    accounts = Accounts(s.auth_path) if s.auth_backend == 'local' else None
    repo = repository or Repository(s)
    app = FastAPI(title='DarsAI — Radman Labs', version='1.0.0')
    app.add_middleware(BodyLimit)

    @app.middleware('http')
    async def security(request: Request, call_next):
        # No proxy headers are trusted here. Deploy behind one trusted proxy only.
        if request.headers.get('content-length', '').isdigit() and int(request.headers['content-length']) > 16000:
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail': 'Request too large'}, status_code=413)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response

    async def user(request: Request, authorization: str = Header('')):
        ip = hashlib.sha256((request.client.host if request.client else 'unknown').encode()).hexdigest()
        state.limit([(f'auth:{ip}', 90, 60)])
        if not authorization.startswith('Bearer '):
            raise HTTPException(401, 'لطفاً وارد حساب خود شوید.')
        token = authorization[7:]
        if s.dev_auth_token and hmac.compare_digest(token, s.dev_auth_token):
            uid = 'local-development'
        elif accounts:
            uid = await asyncio.to_thread(accounts.verify, token)
        else:
            if not s.supabase_url or not s.supabase_anon_key:
                raise HTTPException(503, 'خدمت حساب کاربری تنظیم نشده است.')
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    r = await client.get(s.supabase_url.rstrip('/') + '/auth/v1/user', headers={'apikey': s.supabase_anon_key, 'Authorization': authorization})
                if r.status_code != 200:
                    raise HTTPException(401, 'نشست شما پایان یافته است؛ دوباره وارد شوید.')
                uid = r.json()['id']
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                raise HTTPException(503, 'خدمت حساب موقتاً در دسترس نیست.') from exc
        owner = hashlib.sha256(uid.encode()).hexdigest()
        state.limit([(f'user-minute:{owner}', s.requests_per_minute, 60), (f'user-day:{owner}', s.requests_per_day, 86400)])
        return owner

    def auth_limit(request, action, maximum):
        ip = hashlib.sha256((request.client.host if request.client else 'unknown').encode()).hexdigest()
        state.limit([(f'{action}:{ip}', maximum, 60)])

    @app.post('/v1/auth/signup')
    def signup(payload: LoginRequest, request: Request):
        if not accounts:
            raise HTTPException(404, 'Local accounts disabled')
        auth_limit(request, 'signup', 3)
        return accounts.signup(payload.email, payload.password)

    @app.post('/v1/auth/login')
    def login(payload: LoginRequest, request: Request):
        if not accounts:
            raise HTTPException(404, 'Local accounts disabled')
        auth_limit(request, 'login', 8)
        return accounts.login(payload.email, payload.password)

    @app.post('/v1/auth/refresh')
    def refresh(payload: RefreshRequest, request: Request):
        if not accounts:
            raise HTTPException(404, 'Local accounts disabled')
        auth_limit(request, 'refresh', 20)
        return accounts.refresh(payload.refresh_token)

    @app.post('/v1/auth/logout', status_code=204)
    def logout(authorization: str = Header('')):
        if accounts and authorization.startswith('Bearer '):
            accounts.logout(authorization[7:])

    def manifest():
        path = Path(s.manifest_path)
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'books': []}

    def book(book_id):
        item = next((b for b in manifest()['books'] if b['id'] == book_id), None)
        if not item:
            raise HTTPException(404, 'کتاب پیدا نشد.')
        if not item.get('approved_for_rag') or not item.get('permission_evidence') or not item.get('verification', {}).get('complete'):
            raise HTTPException(409, 'این کتاب هنوز اجازه استفاده و تأیید علمی ندارد.')
        return item

    async def retrieve(payload):
        item = book(payload.book_id)
        try:
            rows = await asyncio.to_thread(repo.search, payload.question, payload.book_id, payload.chapter, item.get('sha256'))
        except Exception as exc:
            raise HTTPException(503, 'جستجوی کتاب موقتاً در دسترس نیست.') from exc
        return rows

    def generation_limit():
        state.limit([('global-generation', s.global_generations_per_day, 86400)])

    @app.get('/health')
    def health():
        return {'status': 'ok', 'brand': 'DarsAI', 'storage_backend': s.storage_backend, 'auth_backend': s.auth_backend, 'database_configured': s.storage_backend == 'sqlite' or bool(s.database_url), 'groq_configured': bool(s.groq_api_key), 'ready_books': sum(bool(b.get('approved_for_rag') and b.get('verification', {}).get('complete')) for b in manifest()['books'])}

    @app.get('/v1/books')
    def books():
        return {'books': [{k: v for k, v in b.items() if k not in {'local_path', 'permission_evidence'}} for b in manifest()['books']]}

    @app.get('/v1/books/{book_id}/chapters')
    async def chapters(book_id: str, owner=Depends(user)):
        item = book(book_id)
        try:
            return {'chapters': await asyncio.to_thread(repo.chapters, book_id, item.get('sha256'))}
        except Exception as exc:
            raise HTTPException(503, 'فهرست فصل‌ها در دسترس نیست.') from exc

    @app.get('/v1/books/{book_id}/pdf')
    def pdf(book_id: str, owner=Depends(user)):
        item = book(book_id)
        if not item.get('approved_for_distribution'):
            raise HTTPException(403, 'اجازه توزیع این کتاب موجود نیست.')
        root = Path(s.books_path).resolve()
        path = (root / f'{book_id}.pdf').resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise HTTPException(404, 'فایل کتاب موجود نیست.')
        return FileResponse(path, media_type='application/pdf', filename=f'{book_id}.pdf')

    @app.post('/v1/tutor')
    async def tutor(payload: TutorRequest, owner=Depends(user)):
        item = book(payload.book_id)
        key = owner + ':' + hashlib.sha256((payload.model_dump_json() + s.groq_model + item.get('sha256', '')).encode()).hexdigest()
        cached = state.cached(key)
        if cached:
            return {**cached, 'cached': True}
        rows = await retrieve(payload)
        if not rows:
            return {'sections': [], 'abstained': True, 'message': 'در کتاب تأییدشده شواهد کافی پیدا نشد. موضوع یا فصل را دقیق‌تر بنویسید.', 'cached': False}
        generation_limit()
        data = await generate(s, payload.model_dump(), rows, {'sections': [{'text': 'توضیح', 'citation_ids': ['id'], 'quote': 'عبارت کوتاه از منبع'}]})
        try:
            sections = validate_sections(data, rows)
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, 'منابع پاسخ تأیید نشد؛ پاسخ نمایش داده نشد.') from exc
        result = {'sections': sections, 'abstained': False, 'cached': False, 'notice': 'توضیح تولیدشده توسط هوش مصنوعی؛ پیوند منبع را بررسی کنید.'}
        state.cache(key, result, s.cache_seconds)
        return result

    @app.post('/v1/quizzes')
    async def quiz(payload: QuizRequest, owner=Depends(user)):
        rows = await retrieve(payload)
        if not rows:
            raise HTTPException(409, 'برای ساخت آزمون شواهد کافی موجود نیست.')
        generation_limit()
        shape = {'questions': [{'prompt': 'سوال', 'options': ['الف', 'ب', 'ج', 'د'] if payload.kind == 'mcq' else [], 'answer': '0' if payload.kind == 'mcq' else 'پاسخ معیار', 'explanation': 'توضیح', 'citation_ids': ['id'], 'quote': 'عبارت منبع'}]}
        data = await generate(s, {**payload.model_dump(), 'instruction': 'Create 3 questions. MCQ answer is zero-based index as string; descriptive answer is rubric.'}, rows, shape)
        try:
            qs = data['questions']
            if not isinstance(qs, list) or not 1 <= len(qs) <= 5:
                raise ValueError('Question count')
            for q in qs:
                if not isinstance(q, dict):
                    raise ValueError('Question must be an object')
                for field in ['prompt', 'answer', 'explanation']:
                    if not isinstance(q.get(field), str) or not 1 <= len(q[field]) <= 2000:
                        raise ValueError('Invalid question')
                if payload.kind == 'mcq' and (not isinstance(q.get('options'), list) or len(q['options']) != 4 or any(not isinstance(x, str) or not 1 <= len(x) <= 500 for x in q['options']) or q['answer'] not in ['0', '1', '2', '3']):
                    raise ValueError('Invalid options')
                q['citations'] = references(q, rows)
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, 'سوال‌های آزمون تأیید نشد.') from exc
        qid = str(uuid.uuid4())
        state.save_quiz(qid, owner, {'kind': payload.kind, 'questions': qs, 'rows': rows})
        return {'id': qid, 'kind': payload.kind, 'questions': [{'prompt': q['prompt'], 'options': q.get('options', []) if payload.kind == 'mcq' else []} for q in qs]}

    @app.post('/v1/quizzes/{qid}/grade')
    async def grade(qid: str, payload: GradeRequest, owner=Depends(user)):
        quiz = state.quiz(qid, owner)
        for row in quiz['rows']:
            book(row['book_id'])
        qs = quiz['questions']
        if len(payload.answers) != len(qs) or any(len(a) > 2000 for a in payload.answers):
            raise HTTPException(422, 'برای هر سوال یک پاسخ کوتاه لازم است.')
        key = owner + ':grade:' + hashlib.sha256((qid + payload.model_dump_json()).encode()).hexdigest()
        cached = state.cached(key)
        if cached:
            return cached
        results = []
        for q, answer in zip(qs, payload.answers):
            if quiz['kind'] == 'mcq':
                score = int(answer == q['answer'])
                feedback = q['explanation']
            else:
                generation_limit()
                data = await generate(s, {'instruction': 'Grade answer against rubric. Score integer 0 or 1; feedback in Dari.', 'question': q['prompt'], 'rubric': q['answer'], 'student_answer': answer}, quiz['rows'], {'score': 0, 'sections': [{'text': 'بازخورد', 'citation_ids': ['id'], 'quote': 'عبارت منبع'}]})
                try:
                    if not isinstance(data, dict) or type(data.get('score')) is not int or data['score'] not in [0, 1]:
                        raise ValueError('Invalid score')
                    score = data['score']
                    feedback = '\n'.join(x['text'] for x in validate_sections(data, quiz['rows']))
                except (ValueError, KeyError, TypeError) as exc:
                    raise HTTPException(502, 'نمره‌دهی تأیید نشد.') from exc
            results.append({'score': score, 'correct_answer': q['answer'], 'feedback': feedback, 'citations': q['citations']})
        result = {'score': sum(r['score'] for r in results), 'total': len(qs), 'results': results, 'notice': 'نمره تمرینی است؛ نمره رسمی مکتب نیست.'}
        state.cache(key, result, min(s.cache_seconds, 86400))
        return result

    @app.delete('/v1/account/data', status_code=204)
    def delete_data(owner=Depends(user)):
        state.erase(owner)

    return app


app = create_app()
