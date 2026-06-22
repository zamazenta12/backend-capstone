import os
import io
import random
from PIL import Image
from fastapi import FastAPI, Depends, File, UploadFile, Form, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from app.auth import get_current_user
from app.database import get_wood_by_name

load_dotenv()

app = FastAPI(
    title="Wood Identification API",
    description="API untuk klasifikasi citra permukaan kayu dan rekomendasi pemanfaatan/alternatif kayu sejenis.",
    version="1.0.0"
)

# ============================================================
# KONFIGURASI CORS (Cross-Origin Resource Sharing)
# ============================================================
# Ambil daftar origin yang diizinkan dari .env untuk fleksibilitas
# Format .env: ALLOWED_ORIGINS=http://localhost:3000,https://yourdomain.com
# Jika tidak diset, default hanya mengizinkan localhost (aman untuk development)
_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost")
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

# Daftar kayu yang didukung sesuai data seed database
WOOD_CLASSES = ["Jati", "Mahoni", "Merbau", "Pinus", "Sengon"]

# Batas ukuran file upload maksimum: 5 MB
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

# Tipe MIME gambar yang diizinkan
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def mock_predict_image(image_bytes: bytes) -> tuple[str, float]:
    """
    Simulasi prediksi citra menggunakan model CNN.
    Fungsi ini mengembalikan nama kayu acak beserta tingkat keyakinan (confidence) simulasi.

    CATATAN: Akan digantikan dengan model MobileNetV2 / CNN asli pada tahap berikutnya.
    Parameter image_bytes sengaja diterima agar signature fungsi ini kompatibel
    dengan model asli yang akan menggantikannya.
    """
    predicted_wood = random.choice(WOOD_CLASSES)
    confidence_score = round(random.uniform(78.50, 98.90), 2)
    return predicted_wood, confidence_score


def validate_image(file: UploadFile, image_bytes: bytes) -> None:
    """
    Memvalidasi file gambar yang diunggah:
    1. Memeriksa tipe MIME (Content-Type header)
    2. Memeriksa ukuran file tidak melebihi batas
    3. Memverifikasi integritas file menggunakan Pillow (bukan sekadar cek ekstensi)

    Raises:
        HTTPException 400: Jika validasi gagal.
    """
    # 1. Validasi tipe MIME
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipe file tidak didukung: '{file.content_type}'. "
                   f"Hanya JPG, PNG, dan WebP yang diizinkan."
        )

    # 2. Validasi ukuran file
    if len(image_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ukuran file terlalu besar ({len(image_bytes) // 1024} KB). "
                   f"Maksimum yang diizinkan adalah {MAX_FILE_SIZE_BYTES // (1024*1024)} MB."
        )

    # 3. Validasi integritas file gambar menggunakan Pillow
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()  # Akan raise exception jika file corrupt atau bukan gambar valid
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File gambar tidak valid atau rusak (corrupt). "
                   "Pastikan file adalah gambar JPG/PNG yang utuh."
        )


@app.get("/", tags=["Health Check"])
def read_root():
    """Endpoint pengecekan status server."""
    return {
        "status": "online",
        "message": "Wood Identification API is running. Secure endpoints are ready."
    }


@app.post("/predict", status_code=status.HTTP_200_OK, tags=["Identifikasi Kayu"])
async def predict_wood(
    file: UploadFile = File(..., description="Foto permukaan kayu tampak dekat (close-up), format JPG/PNG, maks 5MB"),
    panjang: float = Form(None, description="Dimensi Panjang kayu dalam cm (opsional)"),
    lebar: float = Form(None, description="Dimensi Lebar kayu dalam cm (opsional)"),
    tinggi: float = Form(None, description="Dimensi Tinggi kayu dalam cm (opsional)"),
    current_user: dict = Depends(get_current_user),
):
    """
    Endpoint utama untuk identifikasi jenis kayu dari foto.

    - Menerima file gambar (JPG/PNG, maks 5MB) dan dimensi opsional.
    - Memerlukan JWT token Supabase yang valid di header: `Authorization: Bearer <token>`.
    - Mengembalikan hasil prediksi, informasi kayu, dan rekomendasi pemanfaatan.
    """
    # 1. Baca bytes gambar terlebih dahulu untuk validasi
    image_bytes = await file.read()

    # 2. Validasi file (tipe, ukuran, dan integritas)
    validate_image(file, image_bytes)

    try:
        # 3. Jalankan prediksi (saat ini menggunakan mock, nanti diganti model CNN)
        predicted_wood, confidence = mock_predict_image(image_bytes)

        # 4. Query informasi lengkap kayu dari database Supabase
        wood_details = get_wood_by_name(predicted_wood)

        if not wood_details:
            # Kayu terprediksi tidak ditemukan di database
            # Kembalikan data minimal sebagai fallback
            wood_details = {
                "id_kayu": None,
                "nama_kayu": predicted_wood,
                "nama_ilmiah": "Tidak diketahui",
                "deskripsi": "Informasi detail kayu ini belum tersedia dalam database.",
                "foto_referensi": None,
                "kelas_kuat": {"nama_kelas": "Tidak diketahui", "karakteristik": ""},
                "pemanfaatan": [],
                "alternatif": []
            }

        # 5. Susun respons lengkap
        return {
            "prediction": {
                "detected_wood": predicted_wood,
                "confidence_percentage": confidence
            },
            "input_dimensions": {
                "panjang": panjang,
                "lebar": lebar,
                "tinggi": tinggi
            },
            "wood_info": wood_details,
            "user_info": {
                "user_id": current_user.get("user_id"),
                "email": current_user.get("email")
            }
        }

    except RuntimeError as e:
        # RuntimeError dari database.py → masalah koneksi/query database
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Layanan database sementara tidak tersedia: {str(e)}"
        )
    except Exception as e:
        # Error tak terduga lainnya
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Terjadi kesalahan internal pada server: {str(e)}"
        )
