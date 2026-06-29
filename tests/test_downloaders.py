import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock
from downloaders.file_downloader import FileDownloader

@pytest.mark.asyncio
async def test_file_downloader_success(tmp_path: Path) -> None:
    """Test that FileDownloader streams response chunks and renames file correctly."""
    dest = tmp_path / "test_episode.mp4"
    downloader = FileDownloader(max_retries=1)
    
    # Setup mock HTTP response with 100 bytes content size
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.headers = {"content-length": "100"}
    
    # Setup stream generator mock
    mock_content = AsyncMock()
    mock_content.iter_chunked = MagicMock()
    
    async def chunk_generator(size):
        yield b"A" * 50
        yield b"B" * 50
        
    mock_content.iter_chunked.return_value = chunk_generator(10)
    mock_response.content = mock_content
    
    # Mock the response context manager
    mock_response_context = MagicMock()
    mock_response_context.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response_context.__aexit__ = AsyncMock(return_value=None)
    
    mock_session = MagicMock()
    mock_session.get.return_value = mock_response_context
    
    # Mock the ClientSession context manager
    mock_session_context = MagicMock()
    mock_session_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session_context.__aexit__ = AsyncMock(return_value=None)
    
    progress_updates = []
    def progress_callback(status: str, percent: float) -> None:
        progress_updates.append((status, percent))
    downloader.progress_callback = progress_callback
    
    with patch("aiohttp.ClientSession", return_value=mock_session_context):
        await downloader.download("http://example.com/video.mp4", dest)
        
    # Check that file was properly written and swapped
    assert dest.exists(), "Download target file was not created"
    with open(dest, "rb") as f:
        data = f.read()
    assert data == b"A" * 50 + b"B" * 50
    
    # Assert progress was triggered
    assert len(progress_updates) > 0
    assert progress_updates[-1][0] == "Completed"
    assert progress_updates[-1][1] == 100.0
