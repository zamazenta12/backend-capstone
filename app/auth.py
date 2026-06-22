import os
import jwt  # PyJWT — kompatibel dengan Python 3.13
from jwt.exceptions import InvalidTokenError, ExpiredSignatureError, DecodeError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv

# Load environment variables dari file .env
load_dotenv()

# Inisialisasi HTTPBearer security scheme untuk FastAPI
security = HTTPBearer()

SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET")

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """
    Middleware dependensi untuk mengamankan endpoint FastAPI.
    Fungsi ini mengambil JWT token dari header 'Authorization: Bearer <token>',
    melakukan decoding, dan memverifikasi tanda tangannya menggunakan
    kunci rahasia JWT Supabase (ditemukan di Settings -> API -> JWT Settings).
    """
    if not SUPABASE_JWT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Konfigurasi server error: SUPABASE_JWT_SECRET tidak diset di file .env"
        )

    token = credentials.credentials
    try:
        # Dekode dan verifikasi JWT token menggunakan algoritma HS256
        # Supabase secara default menggunakan HS256 untuk penandatanganan JWT
        # options={"verify_aud": False} karena audience Supabase bisa berupa string "authenticated"
        payload = jwt.decode(
            token,
            SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_aud": False}  # Supabase audience default: "authenticated"
        )

        # Ambil user ID (UUID) dari field 'sub' (subject) di dalam payload JWT
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token tidak valid: field 'sub' (user_id) tidak ditemukan di payload"
            )

        return {
            "user_id": user_id,
            "email": payload.get("email"),
            "role": payload.get("role")
        }

    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sudah kedaluwarsa. Silakan login kembali."
        )
    except DecodeError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token tidak valid: gagal mendekode token."
        )
    except InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token tidak valid: {str(e)}"
        )
