
from pydantic import BaseModel


class AudioUploadResponse(BaseModel):
    audio_id: str
    filename: str
    original_name: str
    content_type: str
    file_size_bytes: int
    duration_seconds: float
    sample_rate: int
    channels: int
    waveform_peaks: list[float]
    stream_url: str
    expires_at: str
