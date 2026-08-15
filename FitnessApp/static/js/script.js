// ===== Theme toggle =====
(function () {
    const root = document.documentElement;
    const stored = localStorage.getItem('hh-theme');
    if (stored) root.setAttribute('data-theme', stored);

    document.addEventListener('DOMContentLoaded', function () {
        const toggle = document.getElementById('themeToggle');
        if (!toggle) return;
        const icon = toggle.querySelector('i');
        const setIcon = () => {
            const isDark = root.getAttribute('data-theme') === 'dark' ||
                (!root.getAttribute('data-theme') && window.matchMedia('(prefers-color-scheme: dark)').matches);
            if (icon) icon.className = isDark ? 'bi bi-sun-fill' : 'bi bi-moon-stars-fill';
        };
        setIcon();
        toggle.addEventListener('click', function () {
            const current = root.getAttribute('data-theme') ||
                (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
            const next = current === 'dark' ? 'light' : 'dark';
            root.setAttribute('data-theme', next);
            localStorage.setItem('hh-theme', next);
            setIcon();
        });
    });
})();

// ===== Flash message auto-dismiss =====
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.hh-alert').forEach(function (alertEl) {
        const close = () => {
            alertEl.style.opacity = '0';
            setTimeout(() => alertEl.remove(), 200);
        };
        const closeBtn = alertEl.querySelector('.hh-alert-close');
        if (closeBtn) closeBtn.addEventListener('click', close);
        setTimeout(close, 5000);
    });
});

// ===== YouTube exercise video search (dashboard) =====
function searchVideos() {
    const activityInput = document.getElementById('activity');
    if (!activityInput) return;
    const activity = activityInput.value;
    const videoContainer = document.getElementById('video-container');
    if (!activity.trim()) return;
    videoContainer.innerHTML = '<p class="text-muted mb-0">Searching...</p>';
    fetch(`/videos?activity=${encodeURIComponent(activity)}`)
        .then(response => response.json())
        .then(data => {
            videoContainer.innerHTML = '';
            if (data.items && data.items.length > 0) {
                const videoId = data.items[0].id.videoId;
                const iframe = document.createElement('iframe');
                iframe.width = '100%';
                iframe.height = '315';
                iframe.src = `https://www.youtube.com/embed/${videoId}`;
                iframe.title = 'Exercise video';
                iframe.frameBorder = '0';
                iframe.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';
                iframe.allowFullscreen = true;
                iframe.style.borderRadius = '10px';
                videoContainer.appendChild(iframe);
            } else {
                videoContainer.innerHTML = '<p class="text-muted mb-0">No videos found. Add a YOUTUBE_API_KEY on the server to enable this.</p>';
            }
        })
        .catch(() => {
            videoContainer.innerHTML = '<p class="text-muted mb-0">Something went wrong searching for videos.</p>';
        });
}

document.addEventListener('DOMContentLoaded', function () {
    const searchBtn = document.getElementById('video-search-btn');
    if (searchBtn) searchBtn.addEventListener('click', searchVideos);
    const activityInput = document.getElementById('activity');
    if (activityInput) {
        activityInput.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                searchVideos();
            }
        });
    }
});

// ===== Water tracker quick-log buttons =====
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.hh-water-btn').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const input = document.getElementById('waterGlasses');
            if (input) input.value = btn.dataset.glasses;
            btn.closest('form').submit();
        });
    });
});
