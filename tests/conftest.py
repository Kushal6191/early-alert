"""Set CPU limits before importing Streamlit or the numerical stack during collection."""

from runtime import single_thread

single_thread()
