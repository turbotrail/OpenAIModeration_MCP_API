from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv
import os
from jose import JWTError, jwt
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend
from fastapi_cache.decorator import cache
from redis import asyncio as aioredis
from contextlib import asynccontextmanager
import bcrypt
from datetime import datetime, timedelta, timezone
import logging
import hashlib

load_dotenv()

# Logging Setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Configuration ---
# Auth Config
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-CHANGE-ME-IN-PROD")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Redis Config
REDIS_HOST = "192.168.0.242"
REDIS_PORT = 6379
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")
CA_CERT_PATH = os.getenv("CA_CERT_PATH", "ca.pem")

# Auth Scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

client = OpenAI()

# --- Auth Helper Functions ---
def get_password_hash(password):
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode('utf-8')

def verify_password(plain_password, hashed_password):
    password_byte_enc = plain_password.encode('utf-8')
    hashed_password_byte_enc = hashed_password.encode('utf-8')
    return bcrypt.checkpw(password_byte_enc, hashed_password_byte_enc)

def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# --- Models ---
class Token(BaseModel):
    access_token: str
    token_type: str

class User(BaseModel):
    username: str
    disabled: bool | None = None

class ModerationRequest(BaseModel):
    text: str

# --- Data ---
fake_users_db = {
    "admin": {
        "username": "admin",
        "password_hash": get_password_hash("secret"), 
        "disabled": False,
    }
}

# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Lifespan: Initializing Redis Cache...")
    redis_url = f"rediss://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}"
    
    try:
        redis = aioredis.from_url(
            redis_url, 
            ssl_cert_reqs="none"
        )
        await redis.ping()
        logger.info("Lifespan: Redis connection PING successful")
        
        FastAPICache.init(RedisBackend(redis), prefix="fastapi-cache")
        logger.info(f"Lifespan: FastAPICache initialized with backend")
    except Exception as e:
        logger.error(f"Lifespan: FAILED to initialize Redis Cache: {e}")

    yield

app = FastAPI(lifespan=lifespan, title="OpenAI Moderation Service")

# --- Endpoints ---

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    user_dict = fake_users_db.get(form_data.username)
    if not user_dict:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not verify_password(form_data.password, user_dict["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user_dict["username"]}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    return username

@app.post("/moderate")
async def moderate(request: Request, body: ModerationRequest, user: str = Depends(get_current_user)):
    try:
        # 1. Generate Cache Key
        text_hash = hashlib.md5(body.text.encode()).hexdigest()
        cache_key = f"fastapi-cache:moderate:{text_hash}"
        
        # 2. Check Cache
        backend = FastAPICache.get_backend()
        cached_value = await backend.get(cache_key) if backend else None
        
        if cached_value:
            logger.info(f"Cache HIT for key: {cache_key}")
            import json
            return json.loads(cached_value)

        # 3. Cache MISS
        logger.info(f"Cache MISS for key: {cache_key} - Calling OpenAI")
        response = client.moderations.create(
            model="omni-moderation-latest",
            input=body.text,
        )
        response_dict = response.model_dump()
        
        # 4. Set Cache
        if backend:
            import json
            # Store as JSON string for 300s
            await backend.set(cache_key, json.dumps(response_dict), expire=300)
            
        return response_dict

    except Exception as e:
        logger.error(f"Error in moderate: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)