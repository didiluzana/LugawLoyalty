from .models import Program

def program_context(request):
    return {"program": Program.current()}
