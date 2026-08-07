# CODEBUDDY.AI

## Overview
CODEBUDDY.AI is an AI-powered coding assistant developed using Python Flask and local Large Language Models (LLMs) through Ollama. It helps users generate, explain, and debug code using prompt engineering and AI reasoning.

## Features
- Generate code from prompts
- Explain existing code
- Debug code
- Clean and user-friendly interface
- Runs completely on a local LLM

## Tech Stack
- Python
- Flask
- HTML
- CSS
- JavaScript
- Ollama
- Phi3 / Mistral LLM

## Project Structure
```
CODEBUDDY.AI/
│── app.py
│── requirements.txt
│── templates/
│── static/
│── README.md
```

## Prerequisites

Before running the project, install:

- Python 3.10+
- Ollama

Download the required model:

```bash
ollama pull phi3
```

or

```bash
ollama pull mistral
```

## Installation

Clone the repository:

```bash
git clone https://github.com/nandagopalb13-cloud/CODEBUDDY.AI.git
```

Move to the project folder:

```bash
cd CODEBUDDY.AI
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the Ollama server:

```bash
ollama serve
```

Run the Flask application:

```bash
python server.py
```

Open your browser and visit:

```
http://127.0.0.1:5000
```

## Note

This project uses Ollama as the local AI inference engine. AI features will work only when the Ollama server is running and the required model is installed.

## Author

**Nanda Gopal B**
