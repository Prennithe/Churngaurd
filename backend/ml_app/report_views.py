from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import os
import pandas as pd
import numpy as np
from django.conf import settings
import base64
import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score, confusion_matrix
from sklearn.preprocessing import LabelEncoder, StandardScaler
import warnings
warnings.filterwarnings('ignore')

@csrf_exempt
def get_cleaned_datasets(request):
    """Get list of all cleaned datasets"""
    try:
        cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
        uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
        
        datasets = []
        
        # Check cleaned datasets
        if os.path.exists(cleaned_dir):
            for file in os.listdir(cleaned_dir):
                if file.endswith('.csv'):
                    file_path = os.path.join(cleaned_dir, file)
                    df = pd.read_csv(file_path)
                    datasets.append({
                        'id': file.replace('cleaned_', '').replace('.csv', ''),
                        'name': file.replace('cleaned_', '').replace('.csv', ''),
                        'file_path': file_path,
                        'rows': len(df),
                        'columns': len(df.columns),
                        'status': 'cleaned'
                    })
        
        # Check uploaded datasets if no cleaned ones
        if not datasets and os.path.exists(uploaded_dir):
            for file in os.listdir(uploaded_dir):
                if file.endswith('.csv'):
                    file_path = os.path.join(uploaded_dir, file)
                    df = pd.read_csv(file_path)
                    datasets.append({
                        'id': file.replace('.csv', ''),
                        'name': file.replace('.csv', ''),
                        'file_path': file_path,
                        'rows': len(df),
                        'columns': len(df.columns),
                        'status': 'uploaded'
                    })
        
        return JsonResponse({'datasets': datasets})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def create_chart_base64(fig):
    """Convert matplotlib figure to base64 string"""
    buffer = io.BytesIO()
    fig.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
    buffer.seek(0)
    image_base64 = base64.b64encode(buffer.getvalue()).decode()
    buffer.close()
    plt.close(fig)
    return f"data:image/png;base64,{image_base64}"

@csrf_exempt
def generate_dataset_report(request):
    """Generate comprehensive dataset report with analytics and charts"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            dataset_id = data.get('dataset_id')
            
            if not dataset_id:
                return JsonResponse({'error': 'dataset_id required'}, status=400)
            
            # Load dataset
            cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
            uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
            
            file_path = None
            if os.path.exists(cleaned_dir):
                cleaned_files = [f for f in os.listdir(cleaned_dir) if dataset_id in f]
                if cleaned_files:
                    file_path = os.path.join(cleaned_dir, cleaned_files[0])
            
            if not file_path and os.path.exists(uploaded_dir):
                uploaded_files = [f for f in os.listdir(uploaded_dir) if dataset_id in f]
                if uploaded_files:
                    file_path = os.path.join(uploaded_dir, uploaded_files[0])
            
            if not file_path:
                return JsonResponse({'error': 'Dataset not found'}, status=404)
            
            df = pd.read_csv(file_path)
            
            # Basic dataset info
            dataset_info = {
                'name': dataset_id,
                'total_rows': int(len(df)),
                'total_columns': int(len(df.columns)),
                'missing_values': int(df.isnull().sum().sum()),
                'duplicates': int(df.duplicated().sum()),
                'memory_usage': f"{df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB"
            }
            
            # Column analysis
            numerical_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
            
            column_analysis = {
                'numerical_columns': int(len(numerical_cols)),
                'categorical_columns': int(len(categorical_cols)),
                'column_details': []
            }
            
            for col in df.columns:
                col_info = {
                    'name': col,
                    'type': str(df[col].dtype),
                    'missing_count': int(df[col].isnull().sum()),
                    'unique_values': int(df[col].nunique())
                }
                
                if col in numerical_cols:
                    col_info.update({
                        'mean': float(df[col].mean()) if not df[col].isnull().all() else 0.0,
                        'std': float(df[col].std()) if not df[col].isnull().all() else 0.0,
                        'min': float(df[col].min()) if not df[col].isnull().all() else 0.0,
                        'max': float(df[col].max()) if not df[col].isnull().all() else 0.0
                    })
                
                column_analysis['column_details'].append(col_info)
            
            # Auto-detect target column
            target_col = None
            for col in df.columns:
                if any(keyword in col.lower() for keyword in ['churn', 'target', 'label', 'class', 'outcome']):
                    target_col = col
                    break
            
            # Target analysis
            target_analysis = {}
            if target_col and target_col in df.columns:
                target_counts = df[target_col].value_counts()
                target_analysis = {
                    'column': target_col,
                    'distribution': {str(k): int(v) for k, v in target_counts.to_dict().items()},
                    'balance_ratio': f"{float(target_counts.min() / target_counts.max() * 100):.1f}%"
                }
            
            # Generate charts
            charts = {}
            
            # 1. Missing values chart
            fig, ax = plt.subplots(figsize=(10, 6))
            missing_data = df.isnull().sum()
            missing_data = missing_data[missing_data > 0]
            if len(missing_data) > 0:
                missing_data.plot(kind='bar', ax=ax)
                ax.set_title('Missing Values by Column')
                ax.set_ylabel('Count')
                plt.xticks(rotation=45)
            else:
                ax.text(0.5, 0.5, 'No Missing Values', ha='center', va='center', transform=ax.transAxes)
                ax.set_title('Missing Values Analysis')
            charts['missing_values'] = create_chart_base64(fig)
            
            # 2. Data types distribution
            fig, ax = plt.subplots(figsize=(8, 6))
            type_counts = df.dtypes.value_counts()
            ax.pie(type_counts.values, labels=type_counts.index, autopct='%1.1f%%')
            ax.set_title('Data Types Distribution')
            charts['data_types'] = create_chart_base64(fig)
            
            # 3. Target distribution (if exists)
            if target_col and target_col in df.columns:
                fig, ax = plt.subplots(figsize=(8, 6))
                target_counts = df[target_col].value_counts()
                ax.pie(target_counts.values, labels=target_counts.index, autopct='%1.1f%%')
                ax.set_title(f'{target_col} Distribution')
                charts['target_distribution'] = create_chart_base64(fig)
            
            # 4. Correlation heatmap for numerical columns
            if len(numerical_cols) > 1:
                fig, ax = plt.subplots(figsize=(12, 8))
                corr_matrix = df[numerical_cols].corr()
                sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0, ax=ax)
                ax.set_title('Correlation Matrix')
                charts['correlation_matrix'] = create_chart_base64(fig)
            
            # 5. Numerical columns distribution
            if len(numerical_cols) > 0:
                fig, axes = plt.subplots(2, 2, figsize=(15, 10))
                axes = axes.flatten()
                for i, col in enumerate(numerical_cols[:4]):
                    if i < len(axes):
                        df[col].hist(bins=30, ax=axes[i])
                        axes[i].set_title(f'{col} Distribution')
                        axes[i].set_xlabel(col)
                        axes[i].set_ylabel('Frequency')
                
                # Hide unused subplots
                for i in range(len(numerical_cols[:4]), len(axes)):
                    axes[i].set_visible(False)
                
                plt.tight_layout()
                charts['numerical_distributions'] = create_chart_base64(fig)
            
            # ML Model Training and Performance
            model_results = {}
            feature_importance = {}
            
            if target_col and target_col in df.columns:
                try:
                    # Prepare data
                    df_ml = df.copy()
                    
                    # Handle target
                    if df[target_col].dtype == 'object':
                        le = LabelEncoder()
                        y = le.fit_transform(df[target_col])
                    else:
                        y = df[target_col].values
                    
                    # Prepare features
                    X = df_ml.drop([target_col], axis=1)
                    
                    # Encode categorical variables
                    categorical_cols_ml = X.select_dtypes(include=['object']).columns
                    for col in categorical_cols_ml:
                        if 'id' not in col.lower():
                            le = LabelEncoder()
                            X[col] = le.fit_transform(X[col].astype(str))
                        else:
                            X = X.drop(col, axis=1)
                    
                    # Scale features
                    scaler = StandardScaler()
                    X_scaled = scaler.fit_transform(X)
                    
                    # Split data
                    X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2, random_state=42)
                    
                    # Train models
                    models = {
                        'RandomForest': RandomForestClassifier(n_estimators=100, random_state=42),
                        'LogisticRegression': LogisticRegression(random_state=42, max_iter=1000),
                        'GradientBoosting': GradientBoostingClassifier(random_state=42),
                        'SVM': SVC(probability=True, random_state=42)
                    }
                    
                    best_model = None
                    best_score = 0
                    
                    for name, model in models.items():
                        try:
                            model.fit(X_train, y_train)
                            y_pred = model.predict(X_test)
                            y_prob = model.predict_proba(X_test)[:, 1] if hasattr(model, 'predict_proba') else y_pred
                            
                            accuracy = accuracy_score(y_test, y_pred)
                            f1 = f1_score(y_test, y_pred)
                            auc = roc_auc_score(y_test, y_prob)
                            
                            model_results[name] = {
                                'accuracy': round(accuracy * 100, 1),
                                'f1_score': round(f1 * 100, 1),
                                'auc_score': round(auc * 100, 1)
                            }
                            
                            if f1 > best_score:
                                best_score = f1
                                best_model = model
                        except:
                            model_results[name] = {'accuracy': 0, 'f1_score': 0, 'auc_score': 0}
                    
                    # Feature importance from best model
                    if best_model and hasattr(best_model, 'feature_importances_'):
                        importances = best_model.feature_importances_
                        feature_names = X.columns
                        feature_importance = {str(name): float(imp) for name, imp in zip(feature_names, importances)}
                        feature_importance = dict(sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:10])
                    
                    # Model performance chart
                    if model_results:
                        fig, ax = plt.subplots(figsize=(12, 6))
                        models_list = list(model_results.keys())
                        f1_scores = [model_results[m]['f1_score'] for m in models_list]
                        
                        bars = ax.bar(models_list, f1_scores)
                        ax.set_title('Model Performance Comparison (F1 Score)')
                        ax.set_ylabel('F1 Score (%)')
                        ax.set_ylim(0, 100)
                        
                        # Add value labels on bars
                        for bar, score in zip(bars, f1_scores):
                            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                                   f'{score}%', ha='center', va='bottom')
                        
                        plt.xticks(rotation=45)
                        charts['model_performance'] = create_chart_base64(fig)
                    
                    # Feature importance chart
                    if feature_importance:
                        fig, ax = plt.subplots(figsize=(10, 6))
                        features = list(feature_importance.keys())
                        importances = list(feature_importance.values())
                        
                        ax.barh(features, importances)
                        ax.set_title('Top 10 Feature Importance')
                        ax.set_xlabel('Importance')
                        charts['feature_importance'] = create_chart_base64(fig)
                
                except Exception as e:
                    print(f"ML training error: {e}")
            
            # Statistical summary
            statistical_summary = {}
            if len(numerical_cols) > 0:
                desc = df[numerical_cols].describe()
                statistical_summary = {str(col): {str(k): float(v) for k, v in desc[col].to_dict().items()} for col in desc.columns}
            
            return JsonResponse({
                'success': True,
                'dataset_info': dataset_info,
                'column_analysis': column_analysis,
                'target_analysis': target_analysis,
                'model_results': model_results,
                'feature_importance': feature_importance,
                'statistical_summary': statistical_summary,
                'charts': charts
            })
            
        except Exception as e:
            return JsonResponse({'error': f'Report generation failed: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'Dataset report endpoint'})