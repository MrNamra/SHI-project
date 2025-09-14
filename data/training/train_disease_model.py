import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Conv2D, MaxPooling2D, Flatten, Dense, Dropout
from tensorflow.keras.optimizers import Adam
import os

# Create a simple CNN model for disease detection
def create_disease_model():
    model = Sequential([
        Conv2D(32, (3, 3), activation='relu', input_shape=(224, 224, 3)),
        MaxPooling2D(2, 2),
        
        Conv2D(64, (3, 3), activation='relu'),
        MaxPooling2D(2, 2),
        
        Conv2D(128, (3, 3), activation='relu'),
        MaxPooling2D(2, 2),
        
        Flatten(),
        Dense(512, activation='relu'),
        Dropout(0.5),
        Dense(5, activation='softmax')  # Adjust based on number of disease classes
    ])
    
    model.compile(optimizer=Adam(learning_rate=0.001),
                  loss='categorical_crossentropy',
                  metrics=['accuracy'])
    
    return model

# This is a placeholder - you would need actual image data to train the model
def train_model():
    # Create a basic model structure
    model = create_disease_model()
    
    # Save the model structure (you would need actual training data)
    model.save('models/disease_model.h5')
    print("Disease model structure saved. You need to train it with actual data.")

if __name__ == '__main__':
    os.makedirs('models', exist_ok=True)
    train_model()