const form = document.getElementById('prompt-form');
const statusEl = document.getElementById('status');
const responseSection = document.getElementById('response-section');
const responseEl = document.getElementById('response');
const sendButton = document.getElementById('send');

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  sendButton.disabled = true;
  statusEl.textContent = 'Sending...';
  responseSection.hidden = true;

  const payload = {
    model: document.getElementById('model').value.trim(),
    temperature: parseFloat(document.getElementById('temperature').value),
    maxOutputTokens: parseInt(document.getElementById('maxOutputTokens').value, 10),
    thinkingLevel: document.getElementById('thinkingLevel').value,
    prompt: document.getElementById('prompt').value,
  };

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      const message =
        data.error && typeof data.error === 'object'
          ? data.error.message
          : data.error;
      throw new Error(message || `Request failed with status ${res.status}`);
    }
    let text = '';
    for (const candidate of data.candidates || []) {
      const parts = candidate.content ? candidate.content.parts || [] : [];
      for (const part of parts) {
        text += part.text || '';
      }
    }
    responseEl.textContent = text || JSON.stringify(data, null, 2);
    responseSection.hidden = false;
    statusEl.textContent = '';
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
  } finally {
    sendButton.disabled = false;
  }
});
