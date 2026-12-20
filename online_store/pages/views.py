# Create your views here.
from django.shortcuts import render


def privacy_policy(request):
    return render(request, 'pages/privacy_policy.html')

def general_conditions(request):
    return render(request, "pages/general_conditions.html")