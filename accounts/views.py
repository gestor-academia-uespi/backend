from django.shortcuts import render


def home(request):
    """Página inicial pública: apresenta o sistema. Não exige login."""
    return render(request, 'home.html')
