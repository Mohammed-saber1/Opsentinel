#!/bin/bash
# Wrapper to run the Opsentinel agent
# Ensures PYTHONPATH includes the current directory

export PYTHONPATH=$PYTHONPATH:$(pwd)
export GROQ_API_KEY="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"
export OPSENTINEL_MODEL="llama-3.3-70b-versatile"
python3 main.py "$@"
