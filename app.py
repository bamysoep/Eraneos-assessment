"""Streamlit UI. Wires implementations into the pipeline; no business logic here."""

import pandas as pd
import streamlit as st

from talk_to_data.factory import create_pipeline
from talk_to_data.logging_setup import configure_logging
from talk_to_data.models import Message
from talk_to_data.pipeline import Pipeline


@st.cache_resource
def get_pipeline() -> Pipeline:
    return create_pipeline()


def main() -> None:
    configure_logging()
    st.title("Talk with your data: Olist")
    history: list[Message] = st.session_state.setdefault("history", [])
    for m in history:
        st.chat_message(m.role).write(m.content)
    if question := st.chat_input("Ask a question about the Olist data"):
        st.chat_message("user").write(question)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                result = get_pipeline().ask(question, history)
            st.write(result.message)
            if result.sql:
                st.code(result.sql, language="sql")
            if result.result:
                st.dataframe(
                    pd.DataFrame(result.result.rows, columns=result.result.columns)
                )
        history += [
            Message(role="user", content=question),
            Message(role="assistant", content=result.message),
        ]


main()
