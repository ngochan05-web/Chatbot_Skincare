import os

# Disable LangChain/LangSmith tracing even if inherited from the host environment.
for key in ('LANGCHAIN_TRACING', 'LANGCHAIN_TRACING_V2', 'LANGSMITH_TRACING'):
    os.environ[key] = 'false'
