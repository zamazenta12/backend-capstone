import os
from functools import lru_cache
from supabase import create_client, Client
from dotenv import load_dotenv

# Load environment variables dari file .env di root folder backend
load_dotenv()

@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    """
    Mengembalikan Supabase Client sebagai singleton (hanya dibuat sekali).
    Menggunakan @lru_cache agar koneksi tidak dibuat ulang di setiap request.
    Client dibuat secara lazy (saat pertama kali dibutuhkan), bukan saat import,
    sehingga server tidak crash saat startup jika .env belum dikonfigurasi.
    """
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")

    if not supabase_url or not supabase_key:
        raise RuntimeError(
            "Konfigurasi server error: SUPABASE_URL atau SUPABASE_KEY "
            "tidak ditemukan. Pastikan file .env sudah ada di folder backend/ "
            "dan berisi nilai yang benar."
        )

    return create_client(supabase_url, supabase_key)


def get_wood_by_name(wood_name: str) -> dict | None:
    """
    Mengambil detail spesies kayu, kelas kuat, kegunaan/pemanfaatan,
    dan rekomendasi alternatif kayu dari Supabase berdasarkan nama kayu.

    Returns:
        dict berisi data kayu lengkap, atau None jika kayu tidak ditemukan.

    Raises:
        RuntimeError: Jika terjadi kesalahan koneksi atau query ke database.
    """
    try:
        supabase = get_supabase_client()

        # 1. Ambil data utama kayu beserta detail kelas kuat (relational join)
        kayu_query = supabase.table("kayu") \
            .select("*, kelas_kuat(*)") \
            .eq("nama_kayu", wood_name) \
            .execute()

        if not kayu_query.data:
            # Kayu tidak ditemukan di database — bukan error, kembalikan None
            return None

        kayu_data = kayu_query.data[0]
        id_kayu = kayu_data["id_kayu"]

        # 2. Ambil data pemanfaatan kayu
        pemanfaatan_query = supabase.table("pemanfaatan") \
            .select("jenis_pemanfaatan, keterangan") \
            .eq("id_kayu", id_kayu) \
            .execute()

        # 3. Ambil data alternatif kayu sejenis beserta info kayu penggantinya
        alternatif_query = supabase.table("alternatif_kayu") \
            .select("alasan_rekomendasi, kayu_pengganti:id_kayu_pengganti(*, kelas_kuat(*))") \
            .eq("id_kayu_utama", id_kayu) \
            .execute()

        # Normalisasi data kelas_kuat agar aman meski nilainya None
        kelas_kuat_data = kayu_data.get("kelas_kuat") or {}

        # Susun respons gabungan
        result = {
            "id_kayu": kayu_data.get("id_kayu"),
            "nama_kayu": kayu_data.get("nama_kayu"),
            "nama_ilmiah": kayu_data.get("nama_ilmiah"),
            "deskripsi": kayu_data.get("deskripsi"),
            "foto_referensi": kayu_data.get("foto_referensi"),
            "kelas_kuat": {
                "nama_kelas": kelas_kuat_data.get("nama_kelas", "Tidak diketahui"),
                "karakteristik": kelas_kuat_data.get("karakteristik", "")
            },
            "pemanfaatan": [
                {
                    "kegunaan": item.get("jenis_pemanfaatan"),
                    "keterangan": item.get("keterangan")
                }
                for item in pemanfaatan_query.data
            ],
            "alternatif": [
                {
                    "nama_kayu_pengganti": (item.get("kayu_pengganti") or {}).get("nama_kayu"),
                    "nama_ilmiah_pengganti": (item.get("kayu_pengganti") or {}).get("nama_ilmiah"),
                    "deskripsi_pengganti": (item.get("kayu_pengganti") or {}).get("deskripsi"),
                    "kelas_kuat_pengganti": (
                        (item.get("kayu_pengganti") or {}).get("kelas_kuat") or {}
                    ).get("nama_kelas", "Tidak diketahui"),
                    "alasan": item.get("alasan_rekomendasi")
                }
                for item in alternatif_query.data
            ]
        }

        return result

    except RuntimeError:
        # Re-raise RuntimeError dari get_supabase_client() agar ditangkap main.py
        raise
    except Exception as e:
        # Tangkap error query database dan re-raise sebagai RuntimeError
        # agar main.py bisa mengembalikan HTTP 503 yang informatif ke client
        raise RuntimeError(f"Gagal mengambil data kayu dari database: {str(e)}") from e
