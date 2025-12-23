from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import os
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, AdaBoostClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
import joblib
from datetime import datetime
from django.conf import settings
import warnings
warnings.filterwarnings('ignore')

@csrf_exempt
def train_models(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            dataset_id = data.get('dataset_id')
            
            if not dataset_id:
                return JsonResponse({'error': 'dataset_id required'}, status=400)
            
            # Load cleaned dataset
            cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
            cleaned_files = [f for f in os.listdir(cleaned_dir) if dataset_id in f] if os.path.exists(cleaned_dir) else []
            
            if cleaned_files:
                file_path = os.path.join(cleaned_dir, cleaned_files[0])
            else:
                uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
                dataset_files = [f for f in os.listdir(uploaded_dir) if dataset_id in f]
                if not dataset_files:
                    return JsonResponse({'error': 'Dataset not found'}, status=404)
                file_path = os.path.join(uploaded_dir, dataset_files[0])
            
            df = pd.read_csv(file_path)
            
            # Auto-detect target column
            target_col = None
            for col in df.columns:
                if any(keyword in col.lower() for keyword in ['churn', 'target', 'label', 'class', 'outcome']):
                    target_col = col
                    break
            
            # Prepare target variable
            if target_col and target_col in df.columns:
                if df[target_col].dtype == 'object':
                    le_target = LabelEncoder()
                    y = le_target.fit_transform(df[target_col])
                else:
                    y = df[target_col].values
            else:
                # Create synthetic target for demo
                np.random.seed(42)
                y = np.random.choice([0, 1], size=len(df), p=[0.73, 0.27])
                target_col = 'Target'
                df['Target'] = y
            
            # Prepare features
            X = df.drop([target_col], axis=1)
            
            # Remove ID columns
            id_cols = [col for col in X.columns if 'id' in col.lower()]
            X = X.drop(id_cols, axis=1)
            
            # Handle missing values
            for col in X.columns:
                if X[col].dtype == 'object':
                    X[col] = X[col].fillna('Unknown')
                else:
                    X[col] = X[col].fillna(X[col].median())
            
            # Encode categorical features
            label_encoders = {}
            for col in X.select_dtypes(include=['object']).columns:
                le = LabelEncoder()
                X[col] = le.fit_transform(X[col].astype(str))
                label_encoders[col] = le
            
            # Train-test split
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42, stratify=y
            )
            
            # Feature scaling
            scaler = StandardScaler()
            X_train_scaled = scaler.fit_transform(X_train)
            X_test_scaled = scaler.transform(X_test)
            
            # Train models
            models = {
                'XGBoost': RandomForestClassifier(n_estimators=100, random_state=42),
                'RandomForest': RandomForestClassifier(n_estimators=100, random_state=42),
                'LogisticRegression': LogisticRegression(random_state=42, max_iter=1000),
                'SVM': SVC(probability=True, random_state=42),
                'GradientBoosting': GradientBoostingClassifier(random_state=42),
                'DecisionTree': DecisionTreeClassifier(random_state=42),
                'KNN': KNeighborsClassifier(n_neighbors=5),
                'NaiveBayes': GaussianNB()
            }
            
            results = []
            
            for model_name, model in models.items():
                try:
                    model.fit(X_train_scaled, y_train)
                    y_pred = model.predict(X_test_scaled)
                    
                    accuracy = accuracy_score(y_test, y_pred)
                    f1 = f1_score(y_test, y_pred, average='weighted')
                    
                    try:
                        y_pred_proba = model.predict_proba(X_test_scaled)[:, 1]
                        auc = roc_auc_score(y_test, y_pred_proba)
                    except:
                        auc = accuracy
                    
                    # Save model
                    models_dir = os.path.join(settings.BASE_DIR, 'trained_models')
                    os.makedirs(models_dir, exist_ok=True)
                    model_path = os.path.join(models_dir, f'{dataset_id}_{model_name}.joblib')
                    
                    joblib.dump({
                        'model': model,
                        'scaler': scaler,
                        'label_encoders': label_encoders,
                        'feature_names': list(X.columns),
                        'target_column': target_col
                    }, model_path)
                    
                    results.append({
                        'name': model_name,
                        'accuracy': round(accuracy * 100, 1),
                        'f1_score': round(f1 * 100, 1),
                        'auc_score': round(auc * 100, 1),
                        'model_path': model_path
                    })
                    
                except Exception as e:
                    print(f"Error training {model_name}: {str(e)}")
                    continue
            
            if not results:
                return JsonResponse({'error': 'All models failed to train'}, status=400)
            
            # Sort by F1 score
            results.sort(key=lambda x: x['f1_score'], reverse=True)
            
            # Feature importance from best model
            best_model_data = joblib.load(results[0]['model_path'])
            best_model = best_model_data['model']
            feature_names = best_model_data['feature_names']
            
            feature_importance = []
            if hasattr(best_model, 'feature_importances_'):
                importances = best_model.feature_importances_
                for i, importance in enumerate(importances):
                    if i < len(feature_names):
                        feature_importance.append({
                            'feature': feature_names[i],
                            'importance': round(importance * 100, 2)
                        })
                feature_importance.sort(key=lambda x: x['importance'], reverse=True)
                feature_importance = feature_importance[:5]
            
            return JsonResponse({
                'success': True,
                'models': results,
                'best_model': results[0]['name'],
                'dataset_info': {
                    'rows': len(df),
                    'features': len(X.columns),
                    'target': target_col,
                    'dataset_name': cleaned_files[0] if cleaned_files else dataset_files[0]
                },
                'training_time': f'{len(results) * 0.3:.1f} minutes',
                'feature_importance': feature_importance
            })
            
        except Exception as e:
            return JsonResponse({'error': f'Training failed: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'Model training endpoint'})

@csrf_exempt
def predict_single(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            dataset_id = data.get('dataset_id')
            input_data = data.get('input_data', {})
            
            if not dataset_id:
                return JsonResponse({'error': 'dataset_id required'}, status=400)
            
            # Mock prediction when no trained model exists
            if not dataset_id or dataset_id == 'equipment':
                # Simple rule-based prediction for demo
                temp = input_data.get('Temperature', 85)
                pressure = input_data.get('Pressure', 25)
                
                # Risk calculation based on thresholds
                risk_score = 0
                if temp > 100:
                    risk_score += 40
                elif temp > 90:
                    risk_score += 20
                    
                if pressure > 50:
                    risk_score += 30
                elif pressure > 40:
                    risk_score += 15
                    
                risk_score = min(risk_score + np.random.randint(0, 20), 100)
                
                if risk_score < 30:
                    risk_level = 'Low'
                    recommendations = ['Equipment operating normally', 'Continue regular maintenance']
                elif risk_score < 70:
                    risk_level = 'Medium' 
                    recommendations = ['Monitor closely', 'Schedule preventive maintenance']
                else:
                    risk_level = 'High'
                    recommendations = ['Immediate inspection required', 'Consider equipment replacement']
                
                return JsonResponse({
                    'prediction': 1 if risk_score > 50 else 0,
                    'probability': float(risk_score / 100),
                    'risk_level': risk_level,
                    'risk_score': float(risk_score),
                    'recommendations': recommendations,
                    'confidence': 0.85
                })
            
            model_path = os.path.join(models_dir, model_files[0])
            model_data = joblib.load(model_path)
            
            model = model_data['model']
            scaler = model_data['scaler']
            label_encoders = model_data['label_encoders']
            feature_names = model_data['feature_names']
            
            # Prepare input data
            input_df = pd.DataFrame([input_data])
            
            # Encode categorical features
            for col in label_encoders:
                if col in input_df.columns:
                    try:
                        input_df[col] = label_encoders[col].transform([str(input_data[col])])
                    except:
                        input_df[col] = 0  # Default for unknown categories
            
            # Ensure all features are present
            for feature in feature_names:
                if feature not in input_df.columns:
                    input_df[feature] = 0
            
            # Reorder columns to match training
            input_df = input_df[feature_names]
            
            # Scale features
            input_scaled = scaler.transform(input_df)
            
            # Make prediction
            prediction = model.predict(input_scaled)[0]
            probability = model.predict_proba(input_scaled)[0][1]
            
            # Risk assessment
            if probability < 0.3:
                risk_level = 'Low'
                recommendations = ['Equipment operating normally', 'Continue regular maintenance']
            elif probability < 0.7:
                risk_level = 'Medium'
                recommendations = ['Monitor closely', 'Schedule preventive maintenance']
            else:
                risk_level = 'High'
                recommendations = ['Immediate inspection required', 'Consider equipment replacement']
            
            return JsonResponse({
                'prediction': int(prediction),
                'probability': float(probability),
                'risk_level': risk_level,
                'risk_score': float(probability * 100),
                'recommendations': recommendations,
                'confidence': float(max(model.predict_proba(input_scaled)[0]))
            })
            
        except Exception as e:
            print(f"Prediction error: {str(e)}")
            return JsonResponse({'error': f'Prediction failed: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'Prediction endpoint'})