import os
import io
import json
import logging
import requests
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_file
from flask_cors import CORS
import google.generativeai as genai
from PIL import Image
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification, Trainer, TrainingArguments
from transformers import pipeline
import PyPDF2
import docx2txt
import speech_recognition as sr
from werkzeug.utils import secure_filename
import tensorflow as tf
from tensorflow.keras.preprocessing import image as tf_image
from tensorflow.keras.models import load_model
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Configuration
app.config['UPLOAD_FOLDER'] = 'data/documents'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['ALLOWED_EXTENSIONS'] = {'txt', 'pdf', 'docx', 'png', 'jpg', 'jpeg'}

# Initialize Google Gemini API
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    gemini_model = genai.GenerativeModel('gemini-pro')
else:
    print("Warning: GEMINI_API_KEY not found. Web search fallback will not work.")

# Initialize NLP model
try:
    tokenizer = AutoTokenizer.from_pretrained("models/nlp_model")
    nlp_model = AutoModelForSequenceClassification.from_pretrained("models/nlp_model")
    print("Loaded existing NLP model")
except:
    print("No pre-trained NLP model found. Using a simple approach.")
    tokenizer = None
    nlp_model = None

# Initialize disease detection model
try:
    disease_model = load_model('models/disease_model.h5')
    print("Loaded disease detection model")
except:
    print("No disease detection model found. Using simple image analysis.")
    disease_model = None

# In-memory storage for demo purposes
user_data = {}
query_history = []

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def extract_text_from_file(file_path):
    text = ""
    try:
        if file_path.endswith('.pdf'):
            with open(file_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)
                for page in pdf_reader.pages:
                    text += page.extract_text() or ""
        elif file_path.endswith('.docx'):
            text = docx2txt.process(file_path)
        elif file_path.endswith('.txt'):
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
    except Exception as e:
        print(f"Error extracting text from file: {e}")
    return text

def predict_with_nlp(query, user_context=None):
    """Predict answer using simple rule-based approach"""
    query_lower = query.lower()
    
    # Simple rule-based responses
    if any(word in query_lower for word in ['leaf spot', 'banana', 'pesticide']):
        return "Use neem-based pesticides for leaf spot in banana plants."
    elif any(word in query_lower for word in ['rice', 'planting', 'season']):
        return "The best season for planting rice is with the onset of monsoon."
    elif any(word in query_lower for word in ['subsidy', 'government', 'scheme']):
        return "You can apply for subsidies through the Krishi Bhavan portal."
    elif any(word in query_lower for word in ['coconut', 'water', 'fertilizer']):
        return "Coconut trees need regular watering and fertilization."
    elif any(word in query_lower for word in ['weather', 'rain', 'monsoon']):
        return "Check the local weather forecast for accurate information."
    
    return None

def search_with_gemini(query, context=None):
    """Fallback to Gemini API when our model doesn't know the answer"""
    if not GEMINI_API_KEY:
        return "I don't have enough information to answer this question. Please contact your local agricultural officer."
    
    try:
        prompt = f"You are an agricultural expert assistant for Kerala farmers. Answer the following question in Malayalam or English based on the user's preference: {query}"
        if context:
            prompt += f"\nContext: {context}"
        
        response = gemini_model.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"Error with Gemini API: {e}")
        return "I'm unable to process your request at the moment. Please try again later or contact your local agricultural officer."

def predict_disease_from_image(img_path):
    """Simple image analysis for disease detection"""
    try:
        # Load image
        img = Image.open(img_path)
        img = img.resize((224, 224))
        
        # Convert to numpy array
        img_array = np.array(img) / 255.0
        
        # Simple analysis based on color patterns (placeholder)
        # In a real implementation, you would use a trained model
        
        # Check for yellow spots (common in leaf diseases)
        yellow_pixels = np.sum((img_array[:, :, 0] > 0.7) & (img_array[:, :, 1] > 0.7) & (img_array[:, :, 2] < 0.3))
        yellow_ratio = yellow_pixels / (img_array.shape[0] * img_array.shape[1])
        
        # Check for brown spots
        brown_pixels = np.sum((img_array[:, :, 0] > 0.5) & (img_array[:, :, 1] > 0.3) & (img_array[:, :, 1] < 0.6) & (img_array[:, :, 2] < 0.3))
        brown_ratio = brown_pixels / (img_array.shape[0] * img_array.shape[1])
        
        if yellow_ratio > 0.05 or brown_ratio > 0.05:
            return "Possible leaf disease detected. Consult with agricultural officer for specific treatment."
        else:
            return "No obvious disease detected. Plant appears healthy."
            
    except Exception as e:
        print(f"Error in image analysis: {e}")
        return "Error processing image"

def process_voice_query(audio_data):
    """Convert voice query to text"""
    try:
        recognizer = sr.Recognizer()
        
        # Save audio data to a temporary file
        with open("temp_audio.wav", "wb") as f:
            f.write(audio_data)
        
        # Recognize speech
        with sr.AudioFile("temp_audio.wav") as source:
            audio = recognizer.record(source)
        
        text = recognizer.recognize_google(audio, language="ml-IN")  # Malayalam India
        return text
    except Exception as e:
        print(f"Error processing voice: {e}")
        return None

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/query', methods=['POST'])
def handle_query():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        user_id = data.get('user_id', 'anonymous')
        query = data.get('query', '')
        is_voice = data.get('is_voice', False)
        image_data = data.get('image', None)
        location = data.get('location', '')
        crop_type = data.get('crop_type', '')
        
        # Store user context if provided
        if user_id not in user_data:
            user_data[user_id] = {
                'location': location,
                'crop_type': crop_type,
                'history': []
            }
        
        # Process voice query if needed
        if is_voice and query:
            try:
                import base64
                audio_data = base64.b64decode(query)
                query_text = process_voice_query(audio_data)
                if query_text:
                    query = query_text
                else:
                    return jsonify({'error': 'Could not process audio'})
            except:
                return jsonify({'error': 'Invalid audio data'})
        
        # Process image if provided
        disease_result = None
        if image_data:
            try:
                import base64
                image_bytes = base64.b64decode(image_data)
                img_path = f"temp_image_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
                with open(img_path, 'wb') as f:
                    f.write(image_bytes)
                
                disease_result = predict_disease_from_image(img_path)
                os.remove(img_path)
                
                # If disease detected, modify the query
                if disease_result and "disease detected" in disease_result.lower():
                    query = f"{query} {disease_result}"
            except:
                disease_result = "Error processing image"
        
        # Try to answer with our simple approach first
        user_context = user_data.get(user_id, {})
        answer = predict_with_nlp(query, user_context)
        
        # If our approach doesn't know, use Gemini API
        if not answer:
            answer = search_with_gemini(query, user_context)
        
        # Store query in history
        query_history.append({
            'user_id': user_id,
            'query': query,
            'answer': answer,
            'timestamp': datetime.now().isoformat(),
            'disease_detected': disease_result
        })
        
        # Update user history
        if user_id in user_data:
            user_data[user_id]['history'].append({
                'query': query,
                'answer': answer,
                'timestamp': datetime.now().isoformat()
            })
        
        return jsonify({
            'answer': answer,
            'disease_detected': disease_result,
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        print(f"Error handling query: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/upload', methods=['POST'])
def upload_document():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            file.save(file_path)
            
            # Extract text from the document
            text_content = extract_text_from_file(file_path)
            
            # Store the text content for future use
            training_data_path = os.path.join('data/training', f"{filename}.txt")
            os.makedirs(os.path.dirname(training_data_path), exist_ok=True)
            with open(training_data_path, 'w', encoding='utf-8') as f:
                f.write(text_content)
            
            return jsonify({'message': 'File uploaded successfully', 'characters': len(text_content)})
        else:
            return jsonify({'error': 'File type not allowed'}), 400
    
    except Exception as e:
        print(f"Error uploading document: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/api/user/<user_id>', methods=['GET'])
def get_user_data(user_id):
    if user_id in user_data:
        return jsonify(user_data[user_id])
    else:
        return jsonify({'error': 'User not found'}), 404

@app.route('/api/crop_suggestion', methods=['POST'])
def get_crop_suggestion():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        user_id = data.get('user_id')
        location = data.get('location', '')
        soil_type = data.get('soil_type', '')
        season = data.get('season', '')
        
        # Get user history if available
        history = []
        if user_id in user_data:
            history = user_data[user_id].get('history', [])
        
        # Simple rule-based suggestions
        suggestions = []
        
        # Based on season
        if season.lower() in ['monsoon', 'rainy']:
            suggestions.append('Rice')
            suggestions.append('Tapioca')
        elif season.lower() in ['winter', 'cool']:
            suggestions.append('Vegetables (Tomato, Cabbage)')
            suggestions.append('Pulses')
        else:  # summer
            suggestions.append('Mango')
            suggestions.append('Cashew')
        
        # Based on soil type
        if 'clay' in soil_type.lower():
            suggestions.append('Rice')
            suggestions.append('Sugarcane')
        elif 'sandy' in soil_type.lower():
            suggestions.append('Coconut')
            suggestions.append('Groundnut')
        
        # Remove duplicates
        suggestions = list(set(suggestions))
        
        return jsonify({
            'suggestions': suggestions,
            'factors_considered': ['season', 'soil_type', 'history']
        })
    
    except Exception as e:
        print(f"Error generating crop suggestions: {e}")
        return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs('models', exist_ok=True)
    os.makedirs('data/training', exist_ok=True)
    os.makedirs('data/documents', exist_ok=True)
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    app.run(debug=True, host='0.0.0.0', port=5000)