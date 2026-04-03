from django.urls import path
from . import views

urlpatterns = [
    # ── Loja pública ──────────────────────────────────────────
    path('', views.produtos, name='home'),
    path('produtos/', views.produtos, name='produtos_publicos'),
    path('checkout/', views.checkout, name='checkout'),
    path('criar-pedido/', views.criar_pedido, name='criar_pedido'),
    path('pix/<str:codigo>/', views.pagina_pix, name='pagina_pix'),

    # ── Admin: Pedidos ────────────────────────────────────────
    path('gerenciar/pedidos/', views.admin_pedidos, name='pedidos'),
    path('gerenciar/pedidos/<int:pedido_id>/marcar-pago/', views.admin_marcar_pago, name='marcar_pago'),
    path('gerenciar/pedidos/<str:codigo>/', views.admin_detalhe_pedido, name='detalhe_pedido'),

    # ── Admin: Produtos ───────────────────────────────────────
    path('gerenciar/produtos/', views.admin_produtos, name='admin_produtos'),
    path('gerenciar/produtos/novo/', views.admin_cadastrar_produto, name='cadastrar_produto'),
    path('gerenciar/produtos/<int:produto_id>/editar/', views.admin_editar_produto, name='editar_produto'),
    path('gerenciar/produtos/<int:produto_id>/deletar/', views.admin_deletar_produto, name='deletar_produto'),
]