from django.db import models
import uuid


CATEGORIAS = [
    ('maquiagem', 'Maquiagem'),
    ('skincare', 'Skincare'),
    ('perfumes', 'Perfumes'),
    ('corpo', 'Corpo e Banho'),
    ('kits', 'Kits'),
    ('outros', 'Outros'),
]

STATUS_PEDIDO = [
    ('pendente', 'Pendente'),
    ('pago', 'Pago'),
    ('enviado', 'Enviado'),
    ('cancelado', 'Cancelado'),
]


class Produto(models.Model):
    nome = models.CharField(max_length=200)
    descricao = models.TextField(blank=True)
    preco = models.DecimalField(max_digits=10, decimal_places=2)
    categoria = models.CharField(max_length=30, choices=CATEGORIAS, default='maquiagem')
    imagem = models.ImageField(upload_to='produtos/', blank=True, null=True)
    novo = models.BooleanField(default=False)
    promocao = models.BooleanField(default=False)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Produto'
        verbose_name_plural = 'Produtos'
        ordering = ['-criado_em']

    def __str__(self):
        return self.nome


class Pedido(models.Model):
    codigo = models.CharField(max_length=8, unique=True, editable=False)
    nome_cliente = models.CharField(max_length=200)
    telefone = models.CharField(max_length=20, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=15, choices=STATUS_PEDIDO, default='pendente')
    pix_copia_cola = models.TextField(blank=True)
    qr_code_imagem = models.ImageField(upload_to='qrcodes/', blank=True, null=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Pedido'
        verbose_name_plural = 'Pedidos'
        ordering = ['-criado_em']

    def __str__(self):
        return f'Pedido #{self.codigo} — {self.nome_cliente}'

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = uuid.uuid4().hex[:8].upper()
        super().save(*args, **kwargs)


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='itens')
    produto = models.ForeignKey(Produto, on_delete=models.SET_NULL, null=True)
    nome_produto = models.CharField(max_length=200)  # snapshot
    preco_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    quantidade = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = 'Item do Pedido'
        verbose_name_plural = 'Itens do Pedido'

    def __str__(self):
        return f'{self.nome_produto} x{self.quantidade}'

    @property
    def subtotal(self):
        return self.preco_unitario * self.quantidade