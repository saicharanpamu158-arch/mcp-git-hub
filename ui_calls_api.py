import requests
import streamlit as st

#ui port = docker host port(Left side) : docker container port(Right side)
API = "http://127.0.0.1:8081"

#.8501 streamlitui
#8081: fast api project backend port
#8000: container port for fast api project backend
#fastapi port = docker host port(Left side)
#fast api container port=docker container port(Right side)
st.title("MCP Chat")

if "history" not in st.session_state:
    st.session_state["history"] = []

query = st.text_input("Ask something")

if st.button("Send") and query:
    try:
        response = requests.post(
            f"{API}/chat",
            json={"query": query},
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        st.session_state["history"].append(
            (query, data["answer"], data.get("tools_used", []))
        )
    except requests.RequestException as error:
        st.error(f"Backend error: {error}")

for user, bot, tools_used in st.session_state["history"]:
    st.markdown(f"**You:** {user}")
    st.markdown(f"**AI:** {bot}")
    if tools_used:
        st.caption("Tools used: " + ", ".join(tools_used))
