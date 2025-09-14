let userId = 'user_' + Math.random().toString(36).substr(2, 9);
let recordedAudio = null;

// Tab navigation
function openTab(tabName) {
    const tabcontent = document.getElementsByClassName("tabcontent");
    for (let i = 0; i < tabcontent.length; i++) {
        tabcontent[i].style.display = "none";
    }
    
    const tablinks = document.getElementsByClassName("tablink");
    for (let i = 0; i < tablinks.length; i++) {
        tablinks[i].className = tablinks[i].className.replace(" active", "");
    }
    
    document.getElementById(tabName).style.display = "block";
    event.currentTarget.className += " active";
}

// Handle image upload preview
document.getElementById('imageUpload').addEventListener('change', function(e) {
    const file = e.target.files[0];
    if (file) {
        const reader = new FileReader();
        reader.onload = function(event) {
            const img = document.createElement('img');
            img.src = event.target.result;
            const preview = document.getElementById('imagePreview');
            preview.innerHTML = '';
            preview.appendChild(img);
        }
        reader.readAsDataURL(file);
    }
});

// Voice recording
document.getElementById('voiceRecordBtn').addEventListener('click', function() {
    if (!recordedAudio) {
        startRecording();
    } else {
        stopRecording();
    }
});

function startRecording() {
    navigator.mediaDevices.getUserMedia({ audio: true })
        .then(stream => {
            const mediaRecorder = new MediaRecorder(stream);
            const audioChunks = [];
            
            mediaRecorder.addEventListener("dataavailable", event => {
                audioChunks.push(event.data);
            });
            
            mediaRecorder.addEventListener("stop", () => {
                recordedAudio = new Blob(audioChunks, { type: 'audio/wav' });
                document.getElementById('voiceRecordBtn').textContent = 'Stop Recording';
                document.getElementById('voiceRecordBtn').style.backgroundColor = '#d32f2f';
            });
            
            mediaRecorder.start();
            
            // Stop recording after 10 seconds
            setTimeout(() => {
                mediaRecorder.stop();
                stream.getTracks().forEach(track => track.stop());
            }, 10000);
        })
        .catch(error => {
            console.error("Error accessing microphone:", error);
            alert("Could not access microphone. Please check permissions.");
        });
}

function stopRecording() {
    document.getElementById('voiceRecordBtn').textContent = 'Record Voice';
    document.getElementById('voiceRecordBtn').style.backgroundColor = '#4CAF50';
    
    // Convert recorded audio to base64 for sending to server
    const reader = new FileReader();
    reader.readAsDataURL(recordedAudio);
    reader.onloadend = function() {
        const base64Audio = reader.result.split(',')[1];
        document.getElementById('queryInput').value = "Voice query recorded...";
        recordedAudio = base64Audio;
    };
}

// Submit query to server
document.getElementById('submitQueryBtn').addEventListener('click', function() {
    const query = document.getElementById('queryInput').value;
    const imageFile = document.getElementById('imageUpload').files[0];
    
    if (!query && !imageFile && !recordedAudio) {
        alert('Please enter a question, upload an image, or record voice');
        return;
    }
    
    const formData = new FormData();
    formData.append('user_id', userId);
    
    if (query) formData.append('query', query);
    if (recordedAudio) formData.append('audio', recordedAudio);
    if (imageFile) formData.append('image', imageFile);
    
    // Show loading state
    document.getElementById('responseArea').innerHTML = 'Processing your request...';
    
    fetch('/api/query', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            document.getElementById('responseArea').innerHTML = `<p class="error">Error: ${data.error}</p>`;
        } else {
            let responseHtml = `<p>${data.answer}</p>`;
            if (data.disease_detected) {
                responseHtml += `<p><strong>Disease detected:</strong> ${data.disease_detected}</p>`;
            }
            responseHtml += `<p class="timestamp">${new Date(data.timestamp).toLocaleString()}</p>`;
            document.getElementById('responseArea').innerHTML = responseHtml;
            
            // Clear inputs
            document.getElementById('queryInput').value = '';
            document.getElementById('imagePreview').innerHTML = '';
            document.getElementById('imageUpload').value = '';
            recordedAudio = null;
            document.getElementById('voiceRecordBtn').textContent = 'Record Voice';
            document.getElementById('voiceRecordBtn').style.backgroundColor = '#4CAF50';
            
            // Refresh history
            loadHistory();
        }
    })
    .catch(error => {
        console.error('Error:', error);
        document.getElementById('responseArea').innerHTML = '<p class="error">Sorry, there was an error processing your request.</p>';
    });
});

// Upload document
function uploadDocument() {
    const fileInput = document.getElementById('documentUpload');
    const file = fileInput.files[0];
    
    if (!file) {
        alert('Please select a file to upload');
        return;
    }
    
    const formData = new FormData();
    formData.append('file', file);
    
    document.getElementById('uploadStatus').innerHTML = 'Uploading...';
    
    fetch('/api/upload', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            document.getElementById('uploadStatus').innerHTML = `<p class="error">Error: ${data.error}</p>`;
        } else {
            document.getElementById('uploadStatus').innerHTML = `<p class="success">${data.message} (${data.characters} characters processed)</p>`;
            fileInput.value = '';
        }
    })
    .catch(error => {
        console.error('Error:', error);
        document.getElementById('uploadStatus').innerHTML = '<p class="error">Upload failed. Please try again.</p>';
    });
}

// Get crop suggestions
function getCropSuggestions() {
    const location = document.getElementById('location').value;
    const soilType = document.getElementById('soilType').value;
    const season = document.getElementById('season').value;
    
    if (!location || !soilType || !season) {
        alert('Please fill all fields');
        return;
    }
    
    const requestData = {
        user_id: userId,
        location: location,
        soil_type: soilType,
        season: season
    };
    
    document.getElementById('suggestionResult').innerHTML = 'Processing...';
    
    fetch('/api/crop_suggestion', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(requestData)
    })
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            document.getElementById('suggestionResult').innerHTML = `<p class="error">Error: ${data.error}</p>`;
        } else {
            let html = `<h3>Recommended Crops:</h3><ul>`;
            data.suggestions.forEach(crop => {
                html += `<li>${crop}</li>`;
            });
            html += `</ul><p>Based on: ${data.factors_considered.join(', ')}</p>`;
            document.getElementById('suggestionResult').innerHTML = html;
        }
    })
    .catch(error => {
        console.error('Error:', error);
        document.getElementById('suggestionResult').innerHTML = '<p class="error">Failed to get suggestions. Please try again.</p>';
    });
}

// Load query history
function loadHistory() {
    fetch(`/api/user/${userId}`)
    .then(response => response.json())
    .then(data => {
        if (data.error) {
            document.getElementById('historyList').innerHTML = `<p>${data.error}</p>`;
        } else {
            let html = '';
            if (data.history && data.history.length > 0) {
                data.history.forEach(item => {
                    html += `
                    <div class="history-item">
                        <div class="history-question">${item.query}</div>
                        <div class="history-answer">${item.answer}</div>
                        <div class="history-date">${new Date(item.timestamp).toLocaleString()}</div>
                    </div>`;
                });
            } else {
                html = '<p>No history yet. Ask a question to get started!</p>';
            }
            document.getElementById('historyList').innerHTML = html;
        }
    })
    .catch(error => {
        console.error('Error loading history:', error);
        document.getElementById('historyList').innerHTML = '<p>Error loading history</p>';
    });
}

// Initialize
document.addEventListener('DOMContentLoaded', function() {
    loadHistory();
});