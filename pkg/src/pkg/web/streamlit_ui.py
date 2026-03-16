"""Optional quick Streamlit UI for local prototyping."""

from __future__ import annotations

import requests

try:
    import streamlit as st  # type: ignore[import-not-found]
except ModuleNotFoundError:  # pragma: no cover - optional dependency path
    st = None


def main() -> None:
    """Run the prototype Streamlit app if dependency is installed."""
    if st is None:
        raise RuntimeError("streamlit is not installed. Install it to use streamlit_ui.")

    api_base = st.sidebar.text_input("API Base", value="http://127.0.0.1:8080")
    st.title("PKGB Quick UI")

    query = st.text_area("Question", "How do I run tests?")
    if st.button("Ask"):
        response = requests.post(
            f"{api_base}/query",
            json={"query": query, "top_k": 8, "use_graph": True},
            timeout=120,
        )
        st.json(response.json())


if __name__ == "__main__":
    main()
