import lancedb
import openai
import pypdfium2
import streamlit


def test_imports():
    assert lancedb and openai and pypdfium2 and streamlit
