document.addEventListener('DOMContentLoaded', function() {
    const themeButton = document.getElementById('theme-toggle');
    function updateThemeButton() {
        const dark = document.documentElement.dataset.theme === 'dark';
        themeButton.textContent = dark ? '浅色模式' : '深色模式';
        themeButton.setAttribute('aria-pressed', String(dark));
    }
    updateThemeButton();
    themeButton.addEventListener('click', () => {
        const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        document.documentElement.dataset.theme = next;
        try { localStorage.setItem('videobook-theme', next); } catch (_) { /* Storage may be disabled. */ }
        updateThemeButton();
        document.dispatchEvent(new Event('videobook-theme-change'));
    });

    const tocButton = document.getElementById('toc-toggle');
    const sidebar = document.getElementById('reader-sidebar');
    const links = Array.from(sidebar.querySelectorAll('a[href^="#"]'));
    function closeToc() {
        sidebar.classList.remove('open');
        tocButton.setAttribute('aria-expanded', 'false');
    }
    tocButton.addEventListener('click', () => {
        tocButton.setAttribute('aria-expanded', String(sidebar.classList.toggle('open')));
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && sidebar.classList.contains('open')) {
            closeToc();
            tocButton.focus();
        }
    });
    function activate(id) {
        links.forEach(link => {
            if (link.hash === '#' + id) link.setAttribute('aria-current', 'location');
            else link.removeAttribute('aria-current');
        });
    }
    links.forEach(link => link.addEventListener('click', () => {
        activate(link.hash.slice(1));
        closeToc();
    }));
    const observer = new IntersectionObserver(entries => {
        const visible = entries.filter(entry => entry.isIntersecting);
        if (visible.length) activate(visible[0].target.id);
    }, { rootMargin: '-90px 0px -65% 0px' });
    links.forEach(link => {
        const heading = document.getElementById(decodeURIComponent(link.hash.slice(1)));
        if (heading) observer.observe(heading);
    });

    // Arithmatex protects TeX from Markdown parsing. Render only its marked nodes,
    // leaving code samples, currency, and Mermaid source untouched.
    document.querySelectorAll('.arithmatex').forEach(node => {
        if (!window.katex) return;
        const source = node.textContent;
        const display = source.startsWith('\\[');
        const tex = source.slice(2, -2);
        try {
            window.katex.render(tex, node, { displayMode: display, throwOnError: false,
                trust: false, maxSize: 20, maxExpand: 1000 });
        } catch (_) { node.textContent = source; }
    });
});

document.addEventListener("DOMContentLoaded", async function() {
            const cards = Array.from(document.querySelectorAll('.mermaid-card'));

            function asMarkdown(source) {
                const runs = source.match(/`+/g) || [];
                const width = Math.max(3, ...runs.map(run => run.length + 1));
                const fence = '`'.repeat(width);
                return fence + 'mermaid\n' + source + (source.endsWith('\n') ? '' : '\n') + fence;
            }

            async function copyText(text) {
                try {
                    if (navigator.clipboard && navigator.clipboard.writeText) {
                        await navigator.clipboard.writeText(text);
                        return true;
                    }
                } catch (_) { /* Fall back when clipboard permissions are denied. */ }
                const previousFocus = document.activeElement;
                const field = document.createElement('textarea');
                field.value = text;
                field.setAttribute('readonly', '');
                field.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
                document.body.appendChild(field);
                field.select();
                let copied = false;
                try { copied = document.execCommand('copy'); } catch (_) { /* Manual selection remains available. */ }
                field.remove();
                if (previousFocus && previousFocus.focus) previousFocus.focus({ preventScroll: true });
                return copied;
            }

            cards.forEach(card => {
                const code = card.querySelector('.mermaid-source code');
                const status = card.querySelector('.mermaid-status');
                card.querySelectorAll('[data-copy]').forEach(button => {
                    button.hidden = false;
                    button.addEventListener('click', async () => {
                        const source = code.textContent;
                        const markdown = button.dataset.copy === 'markdown';
                        const copied = await copyText(markdown ? asMarkdown(source) : source);
                        status.textContent = copied
                            ? (markdown ? 'Markdown 已复制，可直接粘贴到笔记中。' : 'Mermaid 源码已复制。')
                            : '自动复制未成功，请展开源码并手动选择复制。';
                        if (!copied) card.querySelector('details').open = true;
                    });
                });
            });
            if (!cards.length) return;

            function loadMermaid() {
                if (window.mermaid) return Promise.resolve();
                return new Promise((resolve, reject) => {
                    const script = document.createElement('script');
                    const timer = setTimeout(() => reject(new Error('Mermaid load timeout')), 12000);
                    script.src = '_assets/vendor/mermaid/mermaid.min.js';
                    script.async = true;
                    script.onload = () => { clearTimeout(timer); resolve(); };
                    script.onerror = () => { clearTimeout(timer); reject(new Error('Mermaid unavailable')); };
                    document.head.appendChild(script);
                });
            }

            try {
                await loadMermaid();
            } catch (_) {
                cards.forEach(card => {
                    card.querySelector('.mermaid-status').textContent = '图表未能加载，仍可查看和复制源码。';
                });
                return;
            }

            async function renderDiagrams() {
            const dark = document.documentElement.dataset.theme === 'dark';
            window.mermaid.initialize({ startOnLoad: false, theme: dark ? 'dark' : 'neutral',
                securityLevel: 'strict', fontFamily: getComputedStyle(document.body).fontFamily });
            for (const card of cards) {
                const source = card.querySelector('.mermaid-source code').textContent;
                const preview = card.querySelector('.mermaid-preview');
                const diagram = document.createElement('div');
                diagram.className = 'mermaid';
                diagram.textContent = source;
                preview.replaceChildren(diagram);
                preview.hidden = false;
                try {
                    await window.mermaid.run({ nodes: [diagram] });
                    if (!card.dataset.rendered) card.querySelector('details').open = false;
                    card.dataset.rendered = 'true';
                } catch (_) {
                    preview.hidden = true;
                    preview.replaceChildren();
                    card.querySelector('details').open = true;
                    card.querySelector('.mermaid-status').textContent = '此图暂时无法渲染，源码仍可复制和修改。';
                }
            }
            }
            let renderQueue = Promise.resolve();
            function scheduleRender() {
                renderQueue = renderQueue.then(renderDiagrams);
            }
            document.addEventListener('videobook-theme-change', scheduleRender);
            scheduleRender();
        });
document.addEventListener("DOMContentLoaded", function() {
            const lightbox = document.createElement('div');
            lightbox.className = 'lightbox';
            lightbox.innerHTML = '<img alt=""><div class="lightbox-caption"></div>';
            document.body.appendChild(lightbox);
            const lbImg = lightbox.querySelector('img');
            const lbCap = lightbox.querySelector('.lightbox-caption');
            let opener = null;
            function openLightbox(src, alt, source) {
                opener = source;
                lbImg.src = src; lbImg.alt = alt || '';
                lbCap.textContent = alt || '';
                lightbox.classList.add('open');
                document.body.style.overflow = 'hidden';
            }
            function closeLightbox() {
                lightbox.classList.remove('open');
                lbImg.src = '';
                document.body.style.overflow = '';
                if (opener) opener.focus({ preventScroll: true });
                opener = null;
            }
            document.querySelectorAll('.screenshot-card img').forEach(function(img) {
                img.tabIndex = 0;
                img.setAttribute('role', 'button');
                img.setAttribute('aria-label', '放大图片：' + img.alt);
                img.addEventListener('click', function() { openLightbox(img.src, img.alt, img); });
                img.addEventListener('keydown', function(e) {
                    if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        openLightbox(img.src, img.alt, img);
                    }
                });
            });
            lightbox.addEventListener('click', closeLightbox);
            document.addEventListener('keydown', function(e) {
                if (e.key === 'Escape' && lightbox.classList.contains('open')) closeLightbox();
            });
            // Lazy images would otherwise be missing from a printed book.
            window.addEventListener('beforeprint', function() {
                document.querySelectorAll('img[loading="lazy"]').forEach(function(img) { img.loading = 'eager'; });
            });
        });
