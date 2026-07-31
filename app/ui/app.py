import streamlit as st

from api import query_api
from components import (
    render_user_message,
    render_assistant_response,
    render_developer_details,
)
from sidebar import render_sidebar
from styles import apply_styles

# --------------------------------------------------
# Page Configuration
# --------------------------------------------------

st.set_page_config(
    page_title="Banking Regulatory Assistant",
    page_icon="🏦",
    layout="wide",
)


apply_styles()

st.title("🏦 Banking Regulatory Assistant")


# --------------------------------------------------
# Sidebar
# --------------------------------------------------

developer_mode = render_sidebar()


# --------------------------------------------------
# Session State
# --------------------------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []


if "chat_history" not in st.session_state:
    st.session_state.chat_history = []


# --------------------------------------------------
# Display Existing Conversation
# --------------------------------------------------

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        if message["role"] == "user":

            render_user_message(message["content"])

        else:

            response = message.get("response", {})

            query_response = response.get("query_response", {})

            render_assistant_response(query_response)

            if developer_mode:

                retrieval = response.get("retrieval", {})

                render_developer_details(retrieval)


# --------------------------------------------------
# Chat Input
# --------------------------------------------------

prompt = st.chat_input("Ask a banking regulation question...")


if prompt:

    # ----------------------------------------------
    # Store User Message (UI)
    # ----------------------------------------------

    st.session_state.messages.append(
        {
            "role": "user",
            "content": prompt,
        }
    )

    # ----------------------------------------------
    # Store User Message (LLM Memory)
    # ----------------------------------------------

    st.session_state.chat_history.append(
        {
            "role": "user",
            "content": prompt,
        }
    )

    with st.chat_message("user"):

        render_user_message(prompt)

    # ----------------------------------------------
    # Call Backend API
    # ----------------------------------------------

    with st.chat_message("assistant"):

        with st.spinner("Processing your query..."):

            # Keep only recent conversation context
            history = st.session_state.chat_history[-10:]

            result, error = query_api(
                query=prompt,
                history=history,
            )

        # ------------------------------------------
        # Error Handling
        # ------------------------------------------

        if error:

            st.error("Unable to process your request.")

            with st.expander("Technical Details"):

                st.code(error)

            st.stop()

        # ------------------------------------------
        # Validate Response
        # ------------------------------------------

        query_response = result.get("query_response", {})

        if not query_response:

            st.error("Invalid response received from API.")

            with st.expander("API Response"):

                st.json(result)

            st.stop()

        # ------------------------------------------
        # Render Assistant Response
        # ------------------------------------------

        render_assistant_response(query_response)

        if developer_mode:

            render_developer_details(result.get("retrieval", {}))

    # ----------------------------------------------
    # Save Assistant Response (UI)
    # ----------------------------------------------

    st.session_state.messages.append(
        {
            "role": "assistant",
            "response": result,
        }
    )

    # ----------------------------------------------
    # Save Assistant Response (LLM Memory)
    # ----------------------------------------------

    assistant_answer = query_response.get("answer", "")

    if assistant_answer:

        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": assistant_answer,
            }
        )
