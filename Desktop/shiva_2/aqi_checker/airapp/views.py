import requests
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import Comment
import json
import pickle
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
import os

WAQI_TOKEN = "4be279f8d8fc73c429d7df1dc26f6a6eabfb8ba1"

# Load the precaution model once at server start
with open('airapp/ml_models/precaution_model.pkl', 'rb') as f:
    precaution_model = pickle.load(f)

def index(request):
    return render(request, 'index.html')

def air_quality_api(request):
    lat = request.GET.get('lat')
    lon = request.GET.get('lon')
    if not lat or not lon:
        return JsonResponse({'error': 'Latitude and longitude required'}, status=400)
    
    try:
        url = f"https://api.waqi.info/feed/geo:{lat};{lon}/?token={WAQI_TOKEN}"
        response = requests.get(url)
        data = response.json()
        if data['status'] == 'ok':
            return JsonResponse(data['data'])
        else:
            return JsonResponse({'error': 'Failed to fetch AQI data'}, status=500)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
@require_POST
def add_comment(request):
    try:
        data = json.loads(request.body)
        comment = Comment.objects.create(
            username=data.get('username'),
            lat=data['lat'],
            lon=data['lon'],
            city=data.get('city'),
            message=data['message']
        )
        return JsonResponse({'id': comment.id, 'timestamp': comment.timestamp.isoformat()})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)

def get_comments(request):
    lat = request.GET.get('lat')
    lon = request.GET.get('lon')
    if not lat or not lon:
        return JsonResponse({'error': 'Latitude and longitude required'}, status=400)

    # Filter comments within a small radius (approx 1km)
    lat = float(lat)
    lon = float(lon)
    comments = Comment.objects.filter(
        lat__range=(lat - 0.01, lat + 0.01),
        lon__range=(lon - 0.01, lon + 0.01)
    ).order_by('-timestamp')

    data = [{
        'id': c.id,
        'username': c.username or 'Anonymous',
        'message': c.message,
        'timestamp': c.timestamp.isoformat(),
        'city': c.city
    } for c in comments]
    return JsonResponse({'comments': data})

def precautions_view(request):
    if request.method == 'GET':
        # Pre-fill AQI values if provided via query params
        pm25 = request.GET.get('pm25', '')
        pm10 = request.GET.get('pm10', '')
        co = request.GET.get('co', '')
        o3 = request.GET.get('o3', '')
        no2 = request.GET.get('no2', '')
        so2 = request.GET.get('so2', '')
        return render(request, 'precautions.html', {
            'pm25': pm25,
            'pm10': pm10,
            'co': co,
            'o3': o3,
            'no2': no2,
            'so2': so2,
        })
    elif request.method == 'POST':
        # Get AQI values from form
        pm25 = float(request.POST.get('pm25', 0))
        pm10 = float(request.POST.get('pm10', 0))
        co = float(request.POST.get('co', 0))
        o3 = float(request.POST.get('o3', 0))
        no2 = float(request.POST.get('no2', 0))
        so2 = float(request.POST.get('so2', 0))

        # Get health flags
        asthma = 1 if request.POST.get('asthma') else 0
        copd = 1 if request.POST.get('copd') else 0
        heart = 1 if request.POST.get('heart') else 0
        kidney = 1 if request.POST.get('kidney') else 0

        # Prepare input for model
        input_data = pd.DataFrame({
            'PM2.5': [pm25],
            'PM10': [pm10],
            'CO': [co],
            'O3': [o3],
            'NO2': [no2],
            'SO2': [so2],
            'Asthma_flag': [asthma],
            'COPD_flag': [copd],
            'Heart_issues_flag': [heart],
            'Kidney_issues_flag': [kidney]
        })

        # Predict precaution
        prediction = precaution_model.predict(input_data)[0]

        return render(request, 'precautions.html', {
            'pm25': pm25,
            'pm10': pm10,
            'co': co,
            'o3': o3,
            'no2': no2,
            'so2': so2,
            'asthma': asthma,
            'copd': copd,
            'heart': heart,
            'kidney': kidney,
            'precaution': prediction,
        })

def trends_view(request):
    if request.method == 'GET':
        return render(request, 'trends.html', {'num_days': 0, 'plots': []})
    elif request.method == 'POST':
        if 'num_days' in request.POST:
            num_days = int(request.POST['num_days'])
            return render(request, 'trends.html', {'num_days': num_days, 'plots': []})
        else:
            # Process data
            num_days = int(request.POST.get('num_days_hidden', 0))
            data = []
            for i in range(1, num_days + 1):
                day_data = {
                    'day': i,
                    'pm25': float(request.POST.get(f'pm25_{i}', 0)),
                    'pm10': float(request.POST.get(f'pm10_{i}', 0)),
                    'co': float(request.POST.get(f'co_{i}', 0)),
                    'o3': float(request.POST.get(f'o3_{i}', 0)),
                    'no2': float(request.POST.get(f'no2_{i}', 0)),
                    'so2': float(request.POST.get(f'so2_{i}', 0)),
                }
                data.append(day_data)

            # Generate plots
            plots = generate_plots(data)
            return render(request, 'trends.html', {'num_days': num_days, 'plots': plots})

def generate_plots(data):
    plots = []
    days = [d['day'] for d in data]
    components = ['pm25', 'pm10', 'co', 'o3', 'no2', 'so2']
    thresholds = {'pm25': 100, 'pm10': 100, 'co': 35, 'o3': 100, 'no2': 80, 'so2': 80}
    labels = {'pm25': 'PM2.5', 'pm10': 'PM10', 'co': 'CO', 'o3': 'O3', 'no2': 'NO2', 'so2': 'SO2'}

    # Line chart for each component
    for comp in components:
        values = [d[comp] for d in data]
        plt.figure(figsize=(10, 5))
        colors = ['red' if v > thresholds[comp] else 'blue' for v in values]
        plt.plot(days, values, marker='o', color='blue')
        for i, (day, val) in enumerate(zip(days, values)):
            if val > thresholds[comp]:
                plt.plot(day, val, 'ro')  # Red marker for unsafe
        plt.title(f'{labels[comp]} Trends Over {len(days)} Days')
        plt.xlabel('Day')
        plt.ylabel(labels[comp])
        plt.grid(True)
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        image_base64 = base64.b64encode(buf.read()).decode('utf-8')
        plots.append(f'data:image/png;base64,{image_base64}')
        plt.close()

    # Bar chart for daily AQI (simple average)
    daily_aqi = []
    for d in data:
        aqi = (d['pm25'] + d['pm10'] + d['co'] + d['o3'] + d['no2'] + d['so2']) / 6
        daily_aqi.append(aqi)
    plt.figure(figsize=(10, 5))
    bars = plt.bar(days, daily_aqi, color=['red' if a > 100 else 'green' for a in daily_aqi])
    plt.title('Daily AQI Comparison')
    plt.xlabel('Day')
    plt.ylabel('Average AQI')
    plt.grid(True)
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    image_base64 = base64.b64encode(buf.read()).decode('utf-8')
    plots.append(f'data:image/png;base64,{image_base64}')
    plt.close()

    return plots
