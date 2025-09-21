
document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('process-form');
    const loading = document.getElementById('loading');
    const progressBar = document.getElementById('progress-bar');
    const progressText = document.getElementById('progress-text');
    const errorDiv = document.getElementById('error');
    const urlInput = document.getElementById('url-input');
    const modelSelect = document.getElementById('model-select');
    
    // Get CSRF token from the form
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
    
    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const url = urlInput.value.trim();
        const model = modelSelect.value;
        
        if (!url) {
            showError('Please enter a URL');
            return;
        }

        // Show loading, hide error
        loading.classList.remove('hidden');
        errorDiv.classList.add('hidden');
        resetProgress();
        
        try {
            const response = await fetch('/process/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken
                },
                body: JSON.stringify({ 
                    url: url,
                    model: model
                })
            });

            const data = await response.json();
            
            if (data.success) {
                // Redirect to result page
                window.location.href = `/result/${data.request_id}/`;
            } else {
                showError(data.error || 'An error occurred');
                loading.classList.add('hidden');
            }
        } catch (error) {
            showError('Network error: ' + error.message);
            loading.classList.add('hidden');
        }
    });

    function showError(message) {
        errorDiv.textContent = message;
        errorDiv.classList.remove('hidden');
    }

    function resetProgress() {
        progressBar.style.width = '0%';
        progressText.textContent = 'Processing...';
    }
    
    // Simulate progress for better UX (optional)
    function simulateProgress() {
        let progress = 0;
        const interval = setInterval(() => {
            progress += Math.random() * 5;
            if (progress > 95) progress = 95;
            progressBar.style.width = progress + '%';
            progressText.textContent = `Processing... ${Math.round(progress)}%`;
        }, 1000);
        
        return interval;
    }
});
