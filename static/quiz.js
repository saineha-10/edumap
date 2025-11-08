
(function(){
  // Defensive wrapper so the script can be safely executed when injected dynamically.
  console.log("quiz.js (improved) executing.");

  function initQuiz() {
    console.log("quiz.js: initQuiz() running");

    // Full questions (use your actual list)
    const QUESTIONS = [
      "I enjoy solving puzzles, logical problems, or brain teasers.",
      "I like understanding how machines, software, or electronic devices work.",
      "I find programming or experimenting with computers interesting.",
      "I prefer working with data, numbers, or charts rather than words.",
      "I get excited about the idea of designing apps, games, or new tech tools.",
      "I am curious about how the human body, animals, or plants function.",
      "I like reading or watching content related to science, experiments, or innovation.",
      "I enjoy doing lab experiments or hands-on projects in science.",
      "I often wonder how diseases can be treated or how medicines work.",
      "I would love a career where I discover or invent new things.",
      "I like dealing with money, budgeting, or managing small ventures.",
      "I enjoy analyzing market trends or imagining new business ideas.",
      "I find economics, accounting, or statistics appealing.",
      "I prefer leadership or managerial roles in group projects.",
      "I’d like to work in corporate, banking, or entrepreneurship.",
      "I enjoy painting, writing, designing, or creating digital content.",
      "I often get ideas for improving how things look or feel.",
      "I prefer expressive work like photography, film, or fashion design.",
      "I would love to work in media, journalism, or social communication.",
      "I like turning my ideas into visually appealing creations.",
      "I like helping people solve their problems or achieve goals.",
      "I am interested in psychology, counseling, or understanding human behavior.",
      "I enjoy teaching, mentoring, or guiding others.",
      "I want a career where I can directly improve others’ lives.",
      "I am drawn to social work, law, or healthcare services.",
      "I like taking the lead in groups or being in charge of planning activities.",
      "I am interested in current affairs, government, and public service.",
      "I am willing to take risks and make tough decisions for a cause.",
      "I am disciplined and enjoy structured tasks or challenges.",
      "I would like to represent or serve my country in an official capacity."
    ];

    // Elements (grab inside init to ensure present when running)
    const startBtn = document.getElementById('startBtn');
    const introBox = document.getElementById('introBox');
    const quizBox = document.getElementById('quizBox');
    const resultBox = document.getElementById('resultBox');
    const qText = document.getElementById('qText');
    const choicesContainer = document.getElementById('choicesContainer');
    const prevBtn = document.getElementById('prevBtn');
    const nextBtn = document.getElementById('nextBtn');
    const saveNextBtn = document.getElementById('saveNextBtn');
    const submitBtn = document.getElementById('submitBtn');
    const progressBarInner = document.getElementById('progressBarInner');
    const progressText = document.getElementById('progressText');
    const savedHint = document.getElementById('savedHint');
    const resultTitle = document.getElementById('resultTitle');
    const resultReason = document.getElementById('resultReason');
    const roadmapContent = document.getElementById('roadmapContent');
    const mermaidContainer = document.getElementById('mermaidContainer');
    const downloadBtn = document.getElementById('downloadBtn');
    const retakeBtn = document.getElementById('retakeBtn');

    // Defensive checks
    if (!startBtn) { console.error("startBtn not found in DOM! Quiz cannot initialize."); return; }
    if (!qText || !choicesContainer) { console.error("quiz DOM elements missing (qText/choicesContainer)."); return; }

    // State
    let index = 0;
    const answers = new Array(QUESTIONS.length).fill(null);
    const options = [1,2,3,4,5];

    function choiceLabel(v) {
      return ['Strongly Disagree','Disagree','Neutral','Agree','Strongly Agree'][v-1];
    }

    function renderQuestion(i) {
      qText.textContent = QUESTIONS[i];
      choicesContainer.innerHTML = '';
      options.forEach(opt => {
        const el = document.createElement('div');
        el.className = 'choice' + (answers[i] === opt ? ' selected' : '');
        el.dataset.score = opt;
        el.innerHTML = `<div style="font-weight:600">${opt}</div><div style="font-size:12px;color:var(--text-medium);margin-top:6px">${choiceLabel(opt)}</div>`;
        el.addEventListener('click', () => {
          answers[i] = opt;
          document.querySelectorAll('.choice').forEach(x => x.classList.remove('selected'));
          el.classList.add('selected');
          savedHint.textContent = 'Answer selected';
        });
        choicesContainer.appendChild(el);
      });

      progressBarInner.style.width = `${Math.round(((i+1)/QUESTIONS.length)*100)}%`;
      progressText.textContent = `Question ${i+1} of ${QUESTIONS.length}`;
      prevBtn.disabled = i === 0;
      if (i === QUESTIONS.length - 1) { nextBtn.style.display = 'none'; submitBtn.style.display = 'inline-block'; }
      else { nextBtn.style.display = 'inline-block'; submitBtn.style.display = 'none'; }
      savedHint.textContent = answers[i] ? 'Previously answered' : '';
    }

    // Bind start
    startBtn.addEventListener('click', () => {
      // prevent double-clicks
      if (startBtn.disabled) return;
      console.log("Start button clicked");
      startBtn.disabled = true;
      const originalHtml = startBtn.innerHTML;
      startBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Starting...';

      setTimeout(() => {
        if (introBox) introBox.style.display = 'none';
        if (quizBox) { quizBox.style.display = 'block'; }
        index = 0;
        renderQuestion(index);
        startBtn.disabled = false;
        startBtn.innerHTML = originalHtml;
      }, 600);
    });

    // Controls
    prevBtn && prevBtn.addEventListener('click', ()=>{ if (index > 0) { index--; renderQuestion(index); }});
    nextBtn && nextBtn.addEventListener('click', ()=> {
      if (!answers[index]) { alert('Select an option before moving to the next question.'); return; }
      if (index < QUESTIONS.length - 1) { index++; renderQuestion(index); }
    });
    saveNextBtn && saveNextBtn.addEventListener('click', ()=> {
      if (!answers[index]) { alert('Select an option to save.'); return; }
      savedHint.textContent = 'Saved ✓';
      setTimeout(()=> savedHint.textContent = '', 900);
      if (index < QUESTIONS.length - 1) { index++; renderQuestion(index); }
      else alert('Last question reached — click Final Submit.');
    });

    submitBtn && submitBtn.addEventListener('click', async ()=> {
      const unanswered = answers.findIndex(a => a === null);
      if (unanswered !== -1) {
        if (!confirm(`You have unanswered questions (first missing at Q${unanswered+1}). Submit anyway?`)) return;
      }
      const payload = {};
      for (let i=0;i<QUESTIONS.length;i++) payload[i+1] = answers[i] === null ? 3 : answers[i];

      submitBtn.disabled = true;
      const oldHtml = submitBtn.innerHTML;
      submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Analyzing...';

      // Show loading overlay
      const loadingOverlay = document.createElement('div');
      loadingOverlay.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(255, 255, 255, 0.9);
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        z-index: 9999;
        font-family: Inter, sans-serif;
      `;
      loadingOverlay.innerHTML = `
        <div style="width:50px; height:50px; border:5px solid #f3f4f6; border-top:5px solid #1f6feb; border-radius:50%; animation:spin 1s linear infinite; margin-bottom:20px;"></div>
        <h3 style="color:#1f6feb; margin-bottom:10px;">Analyzing Your Responses</h3>
        <p style="color:#6b7280; text-align:center; max-width:300px;">Our AI is processing your answers to provide personalized career recommendations...</p>
        <style>
          @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
          }
        </style>
      `;
      document.body.appendChild(loadingOverlay);

      try {
        const r = await fetch('/api/quiz/analyze', {
          method:'POST',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({ answers: payload })
        });
        if (r.status === 403) { alert('Please log in'); window.location.href = '/login'; return; }
        if (!r.ok) { throw new Error('server error'); }
        const json = await r.json();
        console.log('analysis result', json);
        showResult(json);
      } catch (err) {
        console.error('submit error', err);
        alert('Failed to analyze quiz: ' + (err.message || err));
      } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = oldHtml;
        if (loadingOverlay && loadingOverlay.parentNode) loadingOverlay.parentNode.removeChild(loadingOverlay);
      }
    });

    function showResult(data) {
      if (quizBox) quizBox.style.display = 'none';
      if (resultBox) resultBox.style.display = 'block';
      const career = data.career_goal || data.careerGoal || data.career || (data.result && data.result.career_goal) || 'Not available';
      const reason = data.summary || data.reason || (data.result && data.result.summary) || '';
      const roadmap = data.roadmap || data.roadmap_steps || (data.result && (data.result.roadmap || data.result.roadmap_steps)) || [];
      resultTitle.textContent = career;
      resultReason.textContent = reason || '';
      roadmapContent.innerHTML = roadmap.length ? `<ol class="result-steps">${roadmap.map(r=>`<li>${r}</li>`).join('')}</ol>` : '<p class="small">No roadmap returned by server.</p>';
      const mermaidText = data.mermaid || (data.result && data.result.mermaid) || null;
      if (mermaidText && mermaidContainer) {
        mermaidContainer.innerHTML = `<div class="mermaid">${mermaidText}</div>`;
        setTimeout(()=> { try { window.mermaid && mermaid.init(undefined, mermaidContainer); } catch(e) { console.warn('mermaid render failed', e); } }, 80);
      } else if (mermaidContainer) mermaidContainer.innerHTML = '';
      if (downloadBtn) {
        downloadBtn.href = '#';
        downloadBtn.onclick = (e)=> { e.preventDefault(); alert('Download not implemented'); };
      }
      if (retakeBtn) retakeBtn.onclick = ()=> { if (resultBox) resultBox.style.display='none'; if (introBox) introBox.style.display='block'; for(let i=0;i<answers.length;i++) answers[i]=null; };
    }

    console.log("quiz.js: initQuiz() completed setup");
  } // end initQuiz

  // Run immediately if DOM is already ready (important for AJAX-inserted pages).
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initQuiz);
  } else {
    // run on next tick to avoid blocking when executed as inline script
    setTimeout(initQuiz, 0);
  }

})(); 
