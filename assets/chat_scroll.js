// Scroll only this conversation pane, never the document or admin dashboard.
(() => {
  if (window.skincareChatScroll) { window.skincareChatScroll.refresh(); return; }
  let state = null, frame = 0, resize;
  const bottom = e => e.scrollHeight - e.clientHeight - e.scrollTop < 36;
  function refresh() {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const pane = document.querySelector('.st-key-chat_message_scroll');
      const shell = document.querySelector('.st-key-conversation_layout');
      const composer = document.querySelector('.st-key-conversation_composer');
      if (!pane || !shell || !composer) { state = null; resize?.disconnect(); return; }
      const thread = document.querySelector('[data-chat-thread]')?.dataset.chatThread;
      const bubbles = pane.querySelectorAll('[data-testid="stChatMessage"]');
      if (!bubbles.length) return;
      const signature = bubbles.length + ':' + bubbles[0].textContent + ':' + bubbles[bubbles.length - 1].textContent;
      const fresh = !state || state.thread !== thread;
      if (fresh) state = {thread, pin: true, top: 0, signature: '', ownSend: false};
      const changed = signature !== state.signature;
      if (pane !== state.pane) {
        state.pane = pane;
        pane.addEventListener('scroll', () => { if (state?.pane === pane) { state.pin = bottom(pane); state.top = pane.scrollTop; updateButton(); } }, {passive: true});
        pane.addEventListener('wheel', e => { if (e.deltaY < 0 && state?.pane === pane) { state.pin = false; state.ownSend = false; } }, {passive: true});
        resize?.disconnect();
        resize = new ResizeObserver(() => { if (state?.pin || state?.ownSend) pane.scrollTop = pane.scrollHeight; updateButton(); });
        resize.observe(pane); resize.observe(composer);
      }
      if (fresh || (changed && (state.pin || state.ownSend))) {
        pane.scrollTop = pane.scrollHeight; state.pin = true; state.ownSend = false;
      } else if (changed) pane.scrollTop = state.top;
      state.signature = signature; updateButton();
    });
  }
  function updateButton() {
    if (!state?.pane) return;
    const shell = document.querySelector('.st-key-conversation_layout');
    const composer = document.querySelector('.st-key-conversation_composer');
    if (!shell || !composer) return;
    let button = shell.querySelector('.chat-jump-bottom');
    if (!button) {
      button = document.createElement('button'); button.type = 'button';
      button.className = 'chat-jump-bottom'; button.textContent = '↓ Xuống cuối';
      button.setAttribute('aria-label', 'Xuống cuối');
      button.addEventListener('click', () => { state.pin = true; state.pane.scrollTo({top: state.pane.scrollHeight, behavior: 'smooth'}); });
      shell.appendChild(button);
    }
    button.style.bottom = `${Math.ceil(composer.getBoundingClientRect().height) + 28}px`;
    const hidden = bottom(state.pane);
    if (button.hidden !== hidden) button.hidden = hidden;
  }
  document.addEventListener('keydown', e => {
    if (state && e.target.closest('.st-key-conversation_composer') && e.key === 'Enter' && !e.shiftKey && !e.isComposing) state.ownSend = true;
  }, true);
  document.addEventListener('click', e => {
    if (state && e.target.closest('.st-key-conversation_composer [data-testid="stChatInputSubmitButton"]')) state.ownSend = true;
  }, true);
  new MutationObserver(events => {
    if (events.some(e => !e.target.closest?.('.chat-jump-bottom'))) refresh();
  }).observe(document.body, {subtree: true, childList: true, characterData: true});
  window.skincareChatScroll = {refresh}; refresh();
})();
