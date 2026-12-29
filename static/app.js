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
      throw new Error(data.error || `Request failed with status ${res.status}`);
    }
    responseEl.textContent = data.text;
    responseSection.hidden = false;
    statusEl.textContent = '';
  } catch (err) {
    statusEl.textContent = `Error: ${err.message}`;
  } finally {
    sendButton.disabled = false;
  }
});
