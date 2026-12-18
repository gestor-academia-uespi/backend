from django.urls import path

from auditoria.views import lista as auditoria_lista

from . import views, presenca

# Os templates em templates/dashboard/ chamam estas rotas pelo nome, ex.: {% url 'dashboard:alunos' %}
app_name = 'dashboard'

urlpatterns = [
    path('', views.inicio, name='inicio'),

    # Alunos (RF14)
    path('alunos/', views.alunos, name='alunos'),
    path('alunos/novo/', views.aluno_novo, name='aluno_novo'),
    path('alunos/<int:pk>/', views.aluno_detalhe, name='aluno_detalhe'),
    path('alunos/<int:pk>/editar/', views.aluno_editar, name='aluno_editar'),
    path('alunos/<int:pk>/inativar/', views.aluno_status, {'ativo': False}, name='aluno_inativar'),
    path('alunos/<int:pk>/reativar/', views.aluno_status, {'ativo': True}, name='aluno_reativar'),
    path('alunos/<int:pk>/vinculo/', views.aluno_vinculo, name='aluno_vinculo'),

    # Treinadores (RF15)
    path('treinadores/', views.treinadores, name='treinadores'),
    path('treinadores/novo/', views.treinador_novo, name='treinador_novo'),
    path('treinadores/<int:pk>/', views.treinador_detalhe, name='treinador_detalhe'),
    path('treinadores/<int:pk>/editar/', views.treinador_editar, name='treinador_editar'),
    path('treinadores/<int:pk>/inativar/', views.treinador_status, {'ativo': False}, name='treinador_inativar'),
    path('treinadores/<int:pk>/reativar/', views.treinador_status, {'ativo': True}, name='treinador_reativar'),

    # Vínculos aluno <-> treinador (RF18)
    path('vinculos/', views.vinculos, name='vinculos'),

    # Matrículas (RF17)
    path('matriculas/', views.matriculas, name='matriculas'),
    path('matriculas/nova/', views.matricula_nova, name='matricula_nova'),
    path('matriculas/<int:pk>/editar/', views.matricula_editar, name='matricula_editar'),
    path('matriculas/<int:pk>/renovar/', views.matricula_renovar, name='matricula_renovar'),
    path('matriculas/<int:pk>/trancar/', views.matricula_acao, {'acao': 'trancar'}, name='matricula_trancar'),
    path('matriculas/<int:pk>/cancelar/', views.matricula_acao, {'acao': 'cancelar'}, name='matricula_cancelar'),
    path('matriculas/<int:pk>/reativar/', views.matricula_acao, {'acao': 'reativar'}, name='matricula_reativar'),
    
        # Planos (RF16)
    path('planos/', views.planos, name='planos'),
    path('planos/novo/', views.plano_novo, name='plano_novo'),
    path('planos/<int:pk>/editar/', views.plano_editar, name='plano_editar'),
    path('planos/<int:pk>/inativar/', views.plano_status, {'ativo': False}, name='plano_inativar'),
    path('planos/<int:pk>/reativar/', views.plano_status, {'ativo': True}, name='plano_reativar'),
    # Exercícios (RF19)
    path('exercicios/', views.exercicios, name='exercicios'),
    path('exercicios/novo/', views.exercicio_novo, name='exercicio_novo'),
    path('exercicios/<int:pk>/editar/', views.exercicio_editar, name='exercicio_editar'),
    path('exercicios/<int:pk>/inativar/', views.exercicio_status, {'ativo': False}, name='exercicio_inativar'),
    path('exercicios/<int:pk>/reativar/', views.exercicio_status, {'ativo': True}, name='exercicio_reativar'),
    # Frequência (RF20)
    path('frequencia/', presenca.registrar_frequencia, name='frequencia'),

    # Avisos e relatórios (RF21)
    path('avisos/', views.avisos, name='avisos'),
    path('relatorios/', views.relatorios, name='relatorios'),
    path('auditoria/', auditoria_lista, name='auditoria'),  # RNF04: consulta da trilha de auditoria

    # Módulos sem requisitos nem models: páginas informativas
    path('financeiro/', views.financeiro, name='financeiro'),
    path('treinos/', views.treinos, name='treinos'),
    path('configuracoes/', views.configuracoes, name='configuracoes'),
]
