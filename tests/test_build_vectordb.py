"""
Tests for the vectordb embedding-model mismatch detection in build_vectordb().

Run with:  pytest tests/
"""

import sys
import os
import json
import pytest
from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# Stub heavy dependencies BEFORE importing hoa_ai.
# This prevents model downloads, GPU init, and network calls during tests.
# ---------------------------------------------------------------------------
for _mod in [
    "gradio",
    "dotenv",
    "langchain_huggingface",
    "langchain_chroma",
    "langchain_groq",
    "langchain_community",
    "langchain_community.document_loaders",
    "langchain_text_splitters",
]:
    sys.modules.setdefault(_mod, MagicMock())

os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ.setdefault("GROQ_MODEL", "test-model")
os.environ.setdefault("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
os.environ.setdefault("CHUNK_SIZE", "1000")
os.environ.setdefault("CHUNK_OVERLAP", "200")
os.environ.setdefault("RETRIEVER_K", "12")

import hoa_ai  # noqa: E402 — must follow the stubs above


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fake_vectordb(tmp_path):
    """Return path to a non-empty fake vectordb directory."""
    d = tmp_path / "vectordb"
    d.mkdir()
    (d / "chroma.sqlite3").write_text("placeholder")
    return d


def _write_config(tmp_path, model_name):
    """Write vectordb_config.json and return its Path."""
    p = tmp_path / "vectordb_config.json"
    p.write_text(json.dumps({"embedding_model": model_name}))
    return p


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestBuildVectordb:

    def test_matching_model_loads_without_error(self, tmp_path):
        """Existing vectordb with a matching model loads cleanly — no error or warning."""
        vectordb_dir = _fake_vectordb(tmp_path)
        config_file = _write_config(tmp_path, "all-MiniLM-L6-v2")

        with patch.multiple(
            "hoa_ai",
            VECTORDB_FOLDER=str(vectordb_dir),
            VECTORDB_CONFIG=str(config_file),
            EMBEDDING_MODEL="all-MiniLM-L6-v2",
            HuggingFaceEmbeddings=MagicMock(),
            Chroma=MagicMock(),
        ):
            result = hoa_ai.build_vectordb()

        assert result is not None

    def test_mismatched_model_raises_value_error(self, tmp_path):
        """ValueError is raised when the stored model name differs from EMBEDDING_MODEL."""
        vectordb_dir = _fake_vectordb(tmp_path)
        config_file = _write_config(tmp_path, "all-MiniLM-L6-v2")

        with patch.multiple(
            "hoa_ai",
            VECTORDB_FOLDER=str(vectordb_dir),
            VECTORDB_CONFIG=str(config_file),
            EMBEDDING_MODEL="all-mpnet-base-v2",    # intentional mismatch
        ):
            with pytest.raises(ValueError) as exc_info:
                hoa_ai.build_vectordb()

        msg = str(exc_info.value)
        assert "all-MiniLM-L6-v2" in msg    # stored model named in error
        assert "all-mpnet-base-v2" in msg    # current model named in error
        assert "vectordb/" in msg            # fix instructions present

    def test_missing_config_warns_and_loads(self, tmp_path, capsys):
        """Legacy vectordb without vectordb_config.json prints a WARNING but still loads."""
        vectordb_dir = _fake_vectordb(tmp_path)
        config_path = tmp_path / "vectordb_config.json"   # intentionally absent

        with patch.multiple(
            "hoa_ai",
            VECTORDB_FOLDER=str(vectordb_dir),
            VECTORDB_CONFIG=str(config_path),
            EMBEDDING_MODEL="all-MiniLM-L6-v2",
            HuggingFaceEmbeddings=MagicMock(),
            Chroma=MagicMock(),
        ):
            result = hoa_ai.build_vectordb()

        captured = capsys.readouterr()
        assert "WARNING" in captured.out
        assert "vectordb_config.json" in captured.out
        assert result is not None

    def test_fresh_build_writes_config(self, tmp_path):
        """A fresh build creates vectordb_config.json recording the current embedding model."""
        docs_dir = tmp_path / "documents"
        docs_dir.mkdir()                                    # empty — no PDFs to process
        config_path = tmp_path / "vectordb_config.json"

        with patch.multiple(
            "hoa_ai",
            DOCS_FOLDER=str(docs_dir),
            VECTORDB_FOLDER=str(tmp_path / "vectordb"),    # absent — triggers fresh build
            VECTORDB_CONFIG=str(config_path),
            EMBEDDING_MODEL="all-MiniLM-L6-v2",
            HuggingFaceEmbeddings=MagicMock(),
            Chroma=MagicMock(),
        ):
            hoa_ai.build_vectordb()

        assert config_path.exists(), "vectordb_config.json was not created during fresh build"
        stored = json.loads(config_path.read_text())
        assert stored["embedding_model"] == "all-MiniLM-L6-v2"
