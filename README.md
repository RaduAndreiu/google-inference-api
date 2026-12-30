# google-inference-api

A simple web client for the Google LLM inference (Generative AI) API.

A browser interface to configure generation settings, send prompts, and receive responses. A small Python backend (standard library only, no dependencies) serves the UI and proxies requests to the Google API, so your API key stays server-side.

## Setup

1. Get an API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Set it as an environment variable:

   ```bash
   export GOOGLE_API_KEY="your-api-key"
   ```

3. Start the server:

   ```bash
   python3 server.py
   ```

4. Open http://127.0.0.1:8000 in your browser.

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `GOOGLE_API_KEY` | — | Required. Google AI Studio API key. |
| `HOST` | `127.0.0.1` | Interface to bind. |
| `PORT` | `8000` | Port to listen on. |

## Usage

- **Model**: any Gemini model name, e.g. `gemini-2.0-flash` (suggestions provided in the UI).
- **Temperature**: 0–2, controls randomness.
- **Max output tokens**: maximum length of the response.
- **Thinking level**: optional `minimal`, `low`, `medium`, `high`, or `xhigh`; leave **Model default** to omit the setting. Support depends on the selected model (Gemini 2.5 series uses `thinkingBudget` instead).
- **Prompt**: your prompt; press Send.

The backend calls `generativelanguage.googleapis.com/v1beta/models/<model>:generateContent` with your key and returns Google's response body. The browser extracts the generated text for display.

## API

`POST /api/generate`

Request body:

```json
{
  "model": "gemini-2.0-flash",
  "temperature": 1.0,
  "maxOutputTokens": 1024,
  "prompt": "Hello!"
}
```

The optional client field `thinkingLevel` is forwarded as `generationConfig.thinkingConfig.thinkingLevel`. An empty value omits it so the model's default applies.

Google responses, including errors, are passed through with their original body, status code, and content type. Requests that fail before reaching Google (for example validation errors or a missing API key) return `{"error": "..."}` with an appropriate HTTP status code.

## Logging

The server logs every HTTP exchange to `http-exchanges.log` in the working directory: client requests and responses, as well as the requests sent to and responses received from the Google API. Each entry contains the timestamp, method, URL, status, headers, and the exact request/response body.

- Set the `LOG_FILE` environment variable to use a different log file.
- The API key (`x-goog-api-key`), authorization, and cookie headers are redacted and never written to the log.
- Note that prompts and model responses are stored verbatim in the log file.
