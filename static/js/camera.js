/* ============================================================
   SmartAttend AI – Real-Time Recognition Camera Module
   ============================================================ */

const VIDEO      = document.getElementById('videoFeed');
const OVERLAY    = document.getElementById('overlayCanvas');
const ctx        = OVERLAY ? OVERLAY.getContext('2d') : null;

let videoStream        = null;
let recognitionInterval = null;
let sessionActive      = false;
let sessionSubjectId   = null;
let recognisedStudents = new Set();   // track marked IDs per session
let fpsCounter         = { frames: 0, last: Date.now() };
let useFrontCamera     = true;
const CAPTURE_FPS      = 2;           // frames/second to send for recognition

// ---- Initialise Camera ----
async function initCamera(facingMode = 'user') {
  try {
    if (videoStream) {
      videoStream.getTracks().forEach(t => t.stop());
    }
    videoStream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode }
    });
    VIDEO.srcObject = videoStream;
    await new Promise(res => { VIDEO.onloadedmetadata = res; });

    OVERLAY.width  = VIDEO.videoWidth;
    OVERLAY.height = VIDEO.videoHeight;

    updateCameraStatus('Ready', 'success');
    document.getElementById('recogniseBtn').disabled = false;
  } catch (err) {
    updateCameraStatus('Camera Error', 'danger');
    showToast('Camera access denied: ' + err.message, 'danger');
    console.error('Camera error:', err);
  }
}

function updateCameraStatus(text, type) {
  const el = document.getElementById('cameraStatus');
  if (!el) return;
  el.textContent = text;
  el.className = `badge badge-${type}`;
}

// ---- Session management ----
async function startSession() {
  const subjectId = document.getElementById('subjectSelect')?.value || null;
  const notes     = document.getElementById('sessionNotes')?.value || '';

  try {
    const data = await apiPost('/attendance/api/start-session', { subject_id: subjectId, notes });
    if (data.success) {
      sessionActive    = true;
      sessionSubjectId = subjectId || null;
      recognisedStudents.clear();
      updateSessionBadge(true);
      document.getElementById('endSessionBtn').disabled = false;
      document.getElementById('startSessionBtn').disabled = true;
      document.getElementById('livenessPanel').style.display = 'block';
      showToast('Attendance session started', 'success');
    }
  } catch (e) {
    showToast('Failed to start session: ' + e.message, 'danger');
  }
}

async function endSession() {
  stopRecognition();
  try {
    await apiPost('/attendance/api/stop-session', {});
  } catch (e) { /* ignore */ }
  sessionActive = false;
  updateSessionBadge(false);
  document.getElementById('endSessionBtn').disabled = true;
  document.getElementById('startSessionBtn').disabled = false;
  document.getElementById('livenessPanel').style.display = 'none';
  showToast(`Session ended — ${recognisedStudents.size} student(s) marked`, 'info');
}

function updateSessionBadge(active) {
  const badge = document.getElementById('sessionBadge');
  if (!badge) return;
  if (active) {
    badge.textContent = '● Session Active';
    badge.className   = 'badge badge-success';
  } else {
    badge.textContent = 'Session Inactive';
    badge.className   = 'badge badge-danger';
  }
}

// ---- Recognition loop ----
function startRecognition() {
  if (!sessionActive) {
    showToast('Please start an attendance session first', 'warning');
    return;
  }
  if (recognitionInterval) return;

  document.getElementById('recogniseBtn').disabled = true;
  document.getElementById('stopBtn').disabled = false;
  updateCameraStatus('Recognising…', 'primary');

  recognitionInterval = setInterval(captureAndRecognise, 1000 / CAPTURE_FPS);
}

function stopRecognition() {
  if (recognitionInterval) {
    clearInterval(recognitionInterval);
    recognitionInterval = null;
  }
  document.getElementById('recogniseBtn').disabled = false;
  document.getElementById('stopBtn').disabled = true;
  clearOverlay();
  updateCameraStatus('Paused', 'warning');
}

// ---- Capture frame & send for recognition ----
async function captureAndRecognise() {
  const tmpCanvas = document.createElement('canvas');
  tmpCanvas.width  = VIDEO.videoWidth  || 640;
  tmpCanvas.height = VIDEO.videoHeight || 480;
  tmpCanvas.getContext('2d').drawImage(VIDEO, 0, 0);
  const imageB64 = tmpCanvas.toDataURL('image/jpeg', 0.8);

  updateFPS();

  try {
    const useLiveness = document.getElementById('livenessToggle')?.checked ?? true;
    const res  = await fetch('/attendance/api/recognize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        image: imageB64,
        subject_id: sessionSubjectId,
        liveness: useLiveness,
      }),
    });
    const data = await res.json();

    handleRecognitionResult(data);
  } catch (e) {
    console.error('Recognition error:', e);
  }
}

function handleRecognitionResult(data) {
  if (!data.success && data.liveness && !data.liveness.is_live) {
    updateLiveness(data.liveness);
    clearOverlay();
    return;
  }

  if (data.liveness) updateLiveness(data.liveness);

  clearOverlay();

  (data.faces || []).forEach(face => {
    const [top, right, bottom, left] = face.location;
    const isKnown = !!face.student_id;
    const color   = isKnown
      ? (face.marked ? '#10b981' : '#6366f1')
      : '#ef4444';

    drawFaceBox(left, top, right - left, bottom - top,
      face.name, face.confidence, color);

    if (isKnown && face.marked && !recognisedStudents.has(face.student_id)) {
      recognisedStudents.add(face.student_id);
      addRecognitionCard(face, true);
      showToast(`✓ ${face.name} marked present`, 'success');
    } else if (isKnown && !face.marked && !recognisedStudents.has(face.student_id)) {
      // Already marked today
      addRecognitionCard(face, false);
    }
  });

  document.getElementById('recognisedCount').textContent =
    `${recognisedStudents.size} Marked`;
}

// ---- Canvas drawing ----
function drawFaceBox(x, y, w, h, name, conf, color = '#6366f1') {
  if (!ctx) return;
  const len = Math.min(w, h) * 0.2;

  ctx.strokeStyle = color;
  ctx.lineWidth   = 3;

  // Corner brackets
  [[x, y, 1, 1], [x+w, y, -1, 1], [x, y+h, 1, -1], [x+w, y+h, -1, -1]].forEach(([px, py, sx, sy]) => {
    ctx.beginPath(); ctx.moveTo(px + sx * len, py); ctx.lineTo(px, py); ctx.lineTo(px, py + sy * len); ctx.stroke();
  });

  // Label background
  if (name && name !== 'Unknown') {
    const label    = conf ? `${name}  ${conf.toFixed(0)}%` : name;
    ctx.font       = '600 13px Inter, sans-serif';
    const tw       = ctx.measureText(label).width;
    ctx.fillStyle  = hexToRgba(color, 0.85);
    ctx.beginPath();
    ctx.roundRect(x, y - 26, tw + 20, 24, 5);
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.fillText(label, x + 10, y - 9);
  }
}

function clearOverlay() {
  if (ctx) ctx.clearRect(0, 0, OVERLAY.width, OVERLAY.height);
}

function hexToRgba(hex, alpha) {
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

// ---- Recognition feed cards ----
function addRecognitionCard(face, justMarked) {
  const feed  = document.getElementById('recognitionFeed');
  const empty = document.getElementById('feedEmpty');
  if (empty) empty.style.display = 'none';

  // Don't duplicate
  if (document.getElementById(`recCard-${face.student_id}`)) return;

  const card = document.createElement('div');
  card.className = 'rec-card';
  card.id = `recCard-${face.student_id}`;

  const initials = face.name.split(' ').map(p => p[0]).join('').slice(0, 2).toUpperCase();
  const timeStr  = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });

  card.innerHTML = `
    <div class="rec-avatar">${initials}</div>
    <div style="flex:1;min-width:0;">
      <div class="fw-600" style="font-size:.9rem;">${face.name}</div>
      <div class="text-muted text-xs">${face.roll_number} • ${timeStr}</div>
      <div style="display:flex;align-items:center;gap:.5rem;margin-top:.3rem;">
        <div class="confidence-bar" style="width:60px">
          <div class="conf-fill" style="width:${face.confidence}%"></div>
        </div>
        <span class="text-xs">${face.confidence.toFixed(1)}%</span>
      </div>
    </div>
    <span class="badge badge-${justMarked ? 'success' : 'secondary'}">
      ${justMarked ? '✓ Marked' : 'Already in'}
    </span>`;

  feed.insertBefore(card, feed.firstChild);
}

function clearFeed() {
  const feed  = document.getElementById('recognitionFeed');
  const empty = document.getElementById('feedEmpty');
  if (feed)  feed.innerHTML = '';
  if (empty) { empty.style.display = ''; feed.appendChild(empty); }
  recognisedStudents.clear();
  document.getElementById('recognisedCount').textContent = '0 Marked';
}

// ---- Liveness indicator ----
function updateLiveness(liveness) {
  const msgEl  = document.getElementById('livenessMsg');
  const fillEl = document.getElementById('livenessFill');
  if (!msgEl || !fillEl) return;

  msgEl.textContent = liveness.message;
  msgEl.style.color = liveness.is_live ? '#10b981' : '#f59e0b';

  const requiredBlinks = 2;
  const pct = Math.min(100, (liveness.blink_count / requiredBlinks) * 100);
  fillEl.style.width = pct + '%';
}

// ---- FPS counter ----
function updateFPS() {
  fpsCounter.frames++;
  const now = Date.now();
  if (now - fpsCounter.last >= 1000) {
    const fpsDom = document.getElementById('fpsDisplay');
    if (fpsDom) fpsDom.textContent = fpsCounter.frames + ' FPS';
    fpsCounter.frames = 0;
    fpsCounter.last   = now;
  }
}

// ---- Flip camera ----
function flipCamera() {
  useFrontCamera = !useFrontCamera;
  initCamera(useFrontCamera ? 'user' : 'environment');
}

// ---- Canvas resize observer ----
if (VIDEO && OVERLAY) {
  const resizeObserver = new ResizeObserver(() => {
    OVERLAY.style.width  = VIDEO.clientWidth  + 'px';
    OVERLAY.style.height = VIDEO.clientHeight + 'px';
  });
  resizeObserver.observe(VIDEO);
}

// ---- Boot ----
if (VIDEO) initCamera();

// Polyfill roundRect for older browsers
if (!CanvasRenderingContext2D.prototype.roundRect) {
  CanvasRenderingContext2D.prototype.roundRect = function(x, y, w, h, r) {
    this.beginPath();
    this.moveTo(x + r, y);
    this.lineTo(x + w - r, y);
    this.quadraticCurveTo(x + w, y, x + w, y + r);
    this.lineTo(x + w, y + h - r);
    this.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    this.lineTo(x + r, y + h);
    this.quadraticCurveTo(x, y + h, x, y + h - r);
    this.lineTo(x, y + r);
    this.quadraticCurveTo(x, y, x + r, y);
    this.closePath();
  };
}
