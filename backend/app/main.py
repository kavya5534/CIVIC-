import base64, hashlib, hmac, os
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, select, func, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

load_dotenv()
DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./civic_connect.db')
SECRET_KEY=os.getenv('SECRET_KEY','replace-this-secret-before-deployment')
opts={'pool_pre_ping':True}
if DATABASE_URL.startswith('sqlite'): opts['connect_args']={'check_same_thread':False}
engine=create_engine(DATABASE_URL,**opts); SessionLocal=sessionmaker(bind=engine,autoflush=False,autocommit=False)
class Base(DeclarativeBase): pass
class User(Base):
 __tablename__='users'
 id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(120)); email:Mapped[str]=mapped_column(String(180),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255)); role:Mapped[str]=mapped_column(String(30),index=True); designation:Mapped[str|None]=mapped_column(String(120),nullable=True); department:Mapped[str|None]=mapped_column(String(120),nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc))
class Problem(Base):
 __tablename__='problems'
 id:Mapped[int]=mapped_column(primary_key=True); title:Mapped[str]=mapped_column(String(180)); description:Mapped[str]=mapped_column(Text); category:Mapped[str]=mapped_column(String(80),index=True); subcategory:Mapped[str]=mapped_column(String(120)); location:Mapped[str]=mapped_column(String(240)); latitude:Mapped[float|None]=mapped_column(nullable=True); longitude:Mapped[float|None]=mapped_column(nullable=True); evidence_url:Mapped[str|None]=mapped_column(Text,nullable=True); status:Mapped[str]=mapped_column(String(30),default='Submitted',index=True); department:Mapped[str]=mapped_column(String(120)); assigned_to:Mapped[str|None]=mapped_column(String(120),nullable=True); escalated:Mapped[bool]=mapped_column(Boolean,default=False); resolution_evidence:Mapped[str|None]=mapped_column(Text,nullable=True); feedback:Mapped[str|None]=mapped_column(Text,nullable=True); rating:Mapped[int|None]=mapped_column(Integer,nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc),index=True); updated_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc)); reporter_id:Mapped[int]=mapped_column(ForeignKey('users.id')); reporter:Mapped[User]=relationship()
class History(Base):
 __tablename__='status_history'
 id:Mapped[int]=mapped_column(primary_key=True); problem_id:Mapped[int]=mapped_column(ForeignKey('problems.id')); status:Mapped[str]=mapped_column(String(30)); note:Mapped[str|None]=mapped_column(Text,nullable=True); changed_by:Mapped[str]=mapped_column(String(120)); created_at:Mapped[datetime]=mapped_column(DateTime,default=lambda:datetime.now(timezone.utc))
CATEGORIES={
 'Garbage Management':['Irregular garbage collection','Overflowing dustbins','Improper waste disposal','Open garbage dumping','Waste not segregated'],
 'Road Problems':['Potholes and damaged roads','Poor road maintenance','Unfinished road construction','Broken road dividers','Missing road signs'],
 'Drainage Problems':['Blocked drainage systems','Sewage water overflowing','Bad smell and water stagnation','Damaged manholes','Rainwater flooding'],
 'Water Supply Issues':['Irregular water supply','Water leakage','Contaminated drinking water','Low water pressure','Broken public water taps'],
 'Street Light Problems':['Non-working streetlights','Poor lighting in public areas','Damaged streetlight poles','Lights switching off frequently'],
 'Footpath and Pedestrian Safety':['Damaged footpaths','Encroached footpaths','Missing pedestrian crossings','Unsafe walking paths'],
 'Stray Animal Management':['Stray dog hazards','Stray cattle on roads','Injured animals','Animal-related road safety risks'],
 'Traffic and Road Safety':['Broken traffic signals','Missing road markings','Damaged speed breakers','Traffic sign damage'],
 'Public Space and Encroachment':['Illegal roadside occupation','Construction debris dumping','Damaged public parks','Unsafe public spaces'],
 'Public Sanitation':['Unclean public toilets','Lack of sanitation facilities','Poor maintenance of public spaces','Unhygienic public areas']}
DEPT={'Garbage Management':'Solid Waste Management','Road Problems':'Roads and Infrastructure','Drainage Problems':'Stormwater and Drainage','Water Supply Issues':'Water Supply','Street Light Problems':'Street Lighting','Footpath and Pedestrian Safety':'Roads and Infrastructure','Stray Animal Management':'Animal Welfare','Traffic and Road Safety':'Traffic and Road Safety','Public Space and Encroachment':'Public Space and Encroachment','Public Sanitation':'Public Health and Sanitation'}
STATUSES=['Submitted','Verified','Assigned','In Progress','Resolved','Rejected','Reopened']
class Register(BaseModel): name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=8,max_length=100)
class Login(BaseModel): email:EmailStr; password:str; role:str|None=None
class ComplaintIn(BaseModel): title:str=Field(min_length=4,max_length=180); description:str=Field(min_length=10,max_length=5000); category:str; subcategory:str; location:str=Field(min_length=2,max_length=240); latitude:float|None=None; longitude:float|None=None; evidence_url:str|None=None
class StatusIn(BaseModel): status:Literal['Submitted','Verified','Assigned','In Progress','Resolved','Rejected','Reopened']; note:str|None=None; resolution_evidence:str|None=None
class AssignIn(BaseModel): department:str=Field(min_length=2,max_length=120); assigned_to:str|None=None
class FeedbackIn(BaseModel): feedback:str=Field(min_length=2,max_length=2000); rating:int=Field(ge=1,le=5)
class UserOut(BaseModel): model_config=ConfigDict(from_attributes=True); id:int; name:str; email:EmailStr; role:str; designation:str|None=None; department:str|None=None; created_at:datetime

def hash_pw(p):
 salt=os.urandom(16); d=hashlib.pbkdf2_hmac('sha256',p.encode(),salt,260000); return base64.b64encode(salt).decode()+'.'+base64.b64encode(d).decode()
def verify_pw(p,s):
 try:
  a,b=s.split('.'); return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',p.encode(),base64.b64decode(a),260000),base64.b64decode(b))
 except Exception:return False
def token(u):
 exp=int((datetime.now(timezone.utc)+timedelta(hours=12)).timestamp()); raw=f'{u.id}:{u.role}:{exp}'; sig=hmac.new(SECRET_KEY.encode(),raw.encode(),hashlib.sha256).hexdigest(); return base64.urlsafe_b64encode(f'{raw}:{sig}'.encode()).decode()
def get_db():
 db=SessionLocal()
 try: yield db
 finally: db.close()
security=HTTPBearer(auto_error=False)
def current_user(c:Annotated[HTTPAuthorizationCredentials|None,Depends(security)],db:Annotated[Session,Depends(get_db)]):
 if not c: raise HTTPException(401,'Please sign in.')
 try:
  uid,role,exp,sig=base64.urlsafe_b64decode(c.credentials).decode().rsplit(':',3); raw=f'{uid}:{role}:{exp}'; expected=hmac.new(SECRET_KEY.encode(),raw.encode(),hashlib.sha256).hexdigest()
  if not hmac.compare_digest(sig,expected) or int(exp)<int(datetime.now(timezone.utc).timestamp()): raise ValueError()
  u=db.get(User,int(uid))
  if not u or u.role!=role: raise ValueError()
  return u
 except Exception: raise HTTPException(401,'Invalid or expired session.')
def roles(*allowed):
 def dep(u:Annotated[User,Depends(current_user)]):
  if u.role not in allowed: raise HTTPException(403,'You do not have permission for this action.')
  return u
 return dep
def out(p):
 return {'id':p.id,'tracking_id':f'CC-{p.created_at:%Y%m%d}-{p.id:05d}','title':p.title,'description':p.description,'category':p.category,'subcategory':p.subcategory,'location':p.location,'latitude':p.latitude,'longitude':p.longitude,'evidence_url':p.evidence_url,'status':p.status,'department':p.department,'assigned_to':p.assigned_to,'escalated':p.escalated,'resolution_evidence':p.resolution_evidence,'feedback':p.feedback,'rating':p.rating,'created_at':p.created_at,'updated_at':p.updated_at,'reporter_id':p.reporter_id,'reporter_name':p.reporter.name}
def seed(db):
 accounts=[('Civic Connect Administrator','admin@civicconnect.org','Admin@123','admin',None,None),('Demo Citizen','citizen@demo.com','Demo@123','citizen',None,None),('Municipal Commissioner','authority@demo.com','Demo@123','authority','Municipal Commissioner',None)]
 for dep in sorted(set(DEPT.values())):
  slug=''.join(ch.lower() for ch in dep if ch.isalnum())
  accounts.append((dep+' Department',slug+'@civicconnect.org','Dept@123','municipal_department',dep+' Officer',dep))
 for name,email,pw,role,designation,department in accounts:
  if not db.scalar(select(User).where(User.email==email)):
   db.add(User(name=name,email=email,password_hash=hash_pw(pw),role=role,designation=designation,department=department))
 for legacy in db.scalars(select(User).where(User.role.in_(['university','industry','college_department']))).all():
  legacy.role='disabled'
 db.commit()
app=FastAPI(title='CIVIC CONNECT API',version='2.0.0')
origins=[x.strip() for x in os.getenv('CORS_ORIGINS','http://localhost:5173').split(',')]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
def migrate_existing_sqlite():
 if not DATABASE_URL.startswith('sqlite'): return
 tables=set(inspect(engine).get_table_names())
 if 'users' in tables:
  user_cols={col['name'] for col in inspect(engine).get_columns('users')}
  if 'department' not in user_cols:
   with engine.begin() as conn: conn.exec_driver_sql('ALTER TABLE users ADD COLUMN department VARCHAR(120)')
 if 'problems' not in tables: return
 existing={col['name'] for col in inspect(engine).get_columns('problems')}
 additions={
  'subcategory':"VARCHAR(120) NOT NULL DEFAULT ''", 'latitude':'FLOAT', 'longitude':'FLOAT',
  'evidence_url':'TEXT', 'department':"VARCHAR(120) NOT NULL DEFAULT 'General Municipal Services'",
  'assigned_to':'VARCHAR(120)', 'escalated':'BOOLEAN NOT NULL DEFAULT 0',
  'resolution_evidence':'TEXT', 'feedback':'TEXT', 'rating':'INTEGER'
 }
 with engine.begin() as conn:
  for name,definition in additions.items():
   if name not in existing: conn.exec_driver_sql(f'ALTER TABLE problems ADD COLUMN {name} {definition}')
  legacy_map={'Potholes':'Road Problems','Overflowing Garbage Bins':'Garbage Management','Broken Streetlights':'Street Light Problems','Water Leakage':'Water Supply Issues','Blocked Drains':'Drainage Problems','Damaged Footpaths':'Footpath and Pedestrian Safety','Stray Animal Hazards':'Stray Animal Management'}
  for old,new_category in legacy_map.items():
   conn.execute(text("UPDATE problems SET category=:new, subcategory=:old WHERE category=:old AND (subcategory IS NULL OR subcategory='')"),{'new':new_category,'old':old})
  conn.execute(text("UPDATE problems SET status='Verified' WHERE status='Under Review'"))
  for category,department in DEPT.items():
   conn.execute(text("UPDATE problems SET department=:department WHERE category=:category AND (department='General Municipal Services' OR department IS NULL)"),{'department':department,'category':category})
@app.on_event('startup')
def startup():
 Base.metadata.create_all(engine); migrate_existing_sqlite(); db=SessionLocal(); seed(db); db.close()
@app.get('/api/health')
def health(): return {'status':'ok','database':'mysql' if DATABASE_URL.startswith('mysql') else 'sqlite-dev'}
@app.get('/api/meta')
def meta(): return {'categories':CATEGORIES,'departments':sorted(set(DEPT.values())),'statuses':STATUSES}
@app.post('/api/auth/register',status_code=201)
def register(x:Register,db:Annotated[Session,Depends(get_db)]):
 if db.scalar(select(User).where(User.email==x.email.lower())): raise HTTPException(409,'Email already registered.')
 u=User(name=x.name.strip(),email=x.email.lower(),password_hash=hash_pw(x.password),role='citizen'); db.add(u); db.commit(); db.refresh(u); return {'access_token':token(u),'user':UserOut.model_validate(u)}
@app.post('/api/auth/login')
def login(x:Login,db:Annotated[Session,Depends(get_db)]):
 u=db.scalar(select(User).where(User.email==x.email.lower()))
 if not u or not verify_pw(x.password,u.password_hash) or u.role not in ('citizen','admin','authority','municipal_department'): raise HTTPException(401,'Incorrect email or password or this account role is no longer supported.')
 if x.role and u.role!=x.role: raise HTTPException(403,f'This account is registered as {u.role}.')
 return {'access_token':token(u),'user':UserOut.model_validate(u)}
@app.get('/api/auth/me',response_model=UserOut)
def me(u:Annotated[User,Depends(current_user)]): return u
@app.get('/api/problems')
def list_problems(db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(current_user)]):
 q=select(Problem).order_by(Problem.created_at.desc())
 if u.role=='citizen': q=q.where(Problem.reporter_id==u.id)
 if u.role=='municipal_department': q=q.where(Problem.department==u.department)
 return [out(p) for p in db.scalars(q).unique().all()]
@app.post('/api/problems',status_code=201)
def create_problem(x:ComplaintIn,db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(roles('citizen'))]):
 if x.category not in CATEGORIES or x.subcategory not in CATEGORIES[x.category]: raise HTTPException(422,'Select a valid civic category and subcategory.')
 p=Problem(**x.model_dump(),department=DEPT[x.category],reporter_id=u.id); db.add(p); db.flush(); db.add(History(problem_id=p.id,status='Submitted',note='Complaint submitted by citizen.',changed_by=u.name)); db.commit(); db.refresh(p); return out(p)
@app.patch('/api/problems/{pid}/status')
def change_status(pid:int,x:StatusIn,db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(roles('admin','authority','municipal_department'))]):
 p=db.get(Problem,pid)
 if not p: raise HTTPException(404,'Complaint not found.')
 if u.role=='municipal_department' and p.department!=u.department: raise HTTPException(403,'This complaint belongs to another department.')
 p.status=x.status
 if x.resolution_evidence: p.resolution_evidence=x.resolution_evidence
 db.add(History(problem_id=p.id,status=x.status,note=x.note,changed_by=u.name)); db.commit(); db.refresh(p); return out(p)
@app.post('/api/problems/{pid}/assign')
def assign(pid:int,x:AssignIn,db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(roles('admin','authority'))]):
 p=db.get(Problem,pid)
 if not p: raise HTTPException(404,'Complaint not found.')
 if x.department not in set(DEPT.values()): raise HTTPException(422,'Unknown department.')
 p.department=x.department; p.assigned_to=x.assigned_to; p.status='Assigned'; db.add(History(problem_id=p.id,status='Assigned',note=f'Assigned to {x.department}.',changed_by=u.name)); db.commit(); db.refresh(p); return out(p)
@app.post('/api/problems/{pid}/escalate')
def escalate(pid:int,db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(roles('admin','authority'))]):
 p=db.get(Problem,pid)
 if not p: raise HTTPException(404,'Complaint not found.')
 p.escalated=True; db.add(History(problem_id=pid,status=p.status,note='Escalated for higher-level review.',changed_by=u.name)); db.commit(); db.refresh(p); return out(p)
@app.post('/api/problems/{pid}/feedback')
def feedback(pid:int,x:FeedbackIn,db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(roles('citizen'))]):
 p=db.get(Problem,pid)
 if not p or p.reporter_id!=u.id: raise HTTPException(404,'Complaint not found.')
 if p.status!='Resolved': raise HTTPException(400,'Feedback is available after resolution.')
 p.feedback=x.feedback; p.rating=x.rating; db.commit(); db.refresh(p); return out(p)
@app.get('/api/problems/{pid}/history')
def history(pid:int,db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(current_user)]):
 p=db.get(Problem,pid)
 if not p or (u.role=='citizen' and p.reporter_id!=u.id) or (u.role=='municipal_department' and p.department!=u.department): raise HTTPException(404,'Complaint not found.')
 return [{'status':h.status,'note':h.note,'changed_by':h.changed_by,'created_at':h.created_at} for h in db.scalars(select(History).where(History.problem_id==pid).order_by(History.created_at.asc())).all()]
@app.get('/api/users',response_model=list[UserOut])
def users(db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(roles('admin'))]): return db.scalars(select(User).where(User.role.in_(['citizen','admin','authority','municipal_department'])).order_by(User.created_at.desc())).all()
@app.get('/api/dashboard')
def dashboard(db:Annotated[Session,Depends(get_db)],u:Annotated[User,Depends(current_user)]):
 q=select(Problem)
 if u.role=='citizen': q=q.where(Problem.reporter_id==u.id)
 if u.role=='municipal_department': q=q.where(Problem.department==u.department)
 rows=db.scalars(q).all(); return {'total':len(rows),'submitted':sum(p.status=='Submitted' for p in rows),'pending':sum(p.status not in ('Resolved','Rejected') for p in rows),'resolved':sum(p.status=='Resolved' for p in rows),'overdue':sum(p.status not in ('Resolved','Rejected') and (datetime.now(timezone.utc).replace(tzinfo=None)-p.created_at.replace(tzinfo=None)).days>=7 for p in rows),'escalated':sum(p.escalated for p in rows)}
