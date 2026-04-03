import json
import qrcode
import io
from decimal import Decimal

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.files.base import ContentFile
from django.conf import settings
from django.db.models import Sum, Q

from pybrcode.pix import Data, Pix

from .models import Produto, Pedido, ItemPedido


# ─────────────────────────────────────────
#  LOJA PÚBLICA
# ─────────────────────────────────────────

def produtos(request):
    """Página principal da loja com todos os produtos ativos."""
    qs = Produto.objects.filter(ativo=True)
    return render(request, 'loja/produtos.html', {'produtos': qs})


def checkout(request):
    """Página de revisão + formulário de pagamento PIX."""
    return render(request, 'loja/checkout.html')


@require_POST
def criar_pedido(request):
    """
    Recebe JSON com { nome, telefone, itens, total } via fetch.
    Cria o Pedido + Itens, gera QR Code PIX e retorna { ok, codigo }.
    """
    try:
        data = json.loads(request.body)
        nome = data.get('nome', '').strip()
        telefone = data.get('telefone', '').strip()
        itens = data.get('itens', [])
        total = Decimal(str(data.get('total', 0)))

        if not nome or not itens:
            return JsonResponse({'ok': False, 'erro': 'Dados inválidos.'}, status=400)

        pedido = Pedido.objects.create(
            nome_cliente=nome,
            telefone=telefone,
            total=total,
        )

        for item in itens:
            produto = None
            try:
                produto = Produto.objects.get(id=item['id'])
            except Produto.DoesNotExist:
                pass
            ItemPedido.objects.create(
                pedido=pedido,
                produto=produto,
                nome_produto=item['name'],
                preco_unitario=Decimal(str(item['price'])),
                quantidade=item.get('qty', 1),
            )

        # ── Geração do BR Code PIX (EMV) — payload válido para apps de banco
        chave_pix = getattr(settings, 'PIX_CHAVE', '07553049344')
        nome_pix = getattr(settings, 'PIX_NOME', 'MARILENE COSMETICOS')
        cidade_pix = getattr(settings, 'PIX_CIDADE', 'TERESINA')

        pix_payload = _gerar_payload_pix_brcode(
            chave=chave_pix,
            nome=nome_pix,
            cidade=cidade_pix,
            valor=total,
            txid=pedido.codigo,
        )
        pedido.pix_copia_cola = pix_payload

        # Gera imagem QR
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(pix_payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        pedido.qr_code_imagem.save(
            f'qr_{pedido.codigo}.png',
            ContentFile(buffer.getvalue()),
            save=False,
        )
        pedido.save()

        return JsonResponse({'ok': True, 'codigo': pedido.codigo})

    except Exception as e:
        return JsonResponse({'ok': False, 'erro': str(e)}, status=500)


def pagina_pix(request, codigo):
    """Página com QR Code após criação do pedido."""
    pedido = get_object_or_404(Pedido, codigo=codigo)
    whatsapp_numero = getattr(settings, 'WHATSAPP_NUMERO', '558894478796')
    msg = (
        f'Olá! Fiz um pedido no site Marilene Cosméticos.\n'
        f'Código: #{pedido.codigo}\n'
        f'Total: R$ {pedido.total}\n'
        f'Segue em anexo o comprovante PIX. 🌸'
    )
    return render(request, 'loja/pix.html', {
        'pedido': pedido,
        'whatsapp_numero': whatsapp_numero,
        'whatsapp_msg': msg,
    })


# ─────────────────────────────────────────
#  ADMIN
# ─────────────────────────────────────────

@staff_member_required
def admin_pedidos(request):
    status_filtro = request.GET.get('status', 'todos')
    qs = Pedido.objects.prefetch_related('itens').all()
    if status_filtro != 'todos':
        qs = qs.filter(status=status_filtro)

    paginator = Paginator(qs, 20)
    pedidos = paginator.get_page(request.GET.get('page'))

    receita = Pedido.objects.filter(status='pago').aggregate(t=Sum('total'))['t'] or 0

    return render(request, 'admin_loja/pedidos.html', {
        'pedidos': pedidos,
        'status_filtro': status_filtro,
        'total_pedidos': Pedido.objects.count(),
        'pedidos_pendentes': Pedido.objects.filter(status='pendente').count(),
        'pedidos_pagos': Pedido.objects.filter(status='pago').count(),
        'receita_total': receita,
    })


@staff_member_required
def admin_detalhe_pedido(request, codigo):
    pedido = get_object_or_404(Pedido, codigo=codigo)
    return render(request, 'admin_loja/detalhe_pedido.html', {'pedido': pedido})


@staff_member_required
@require_POST
def admin_marcar_pago(request, pedido_id):
    pedido = get_object_or_404(Pedido, id=pedido_id)
    pedido.status = 'pago'
    pedido.save()
    messages.success(request, f'Pedido #{pedido.codigo} marcado como pago.')
    # ✅ CORRIGIDO: sem namespace 'admin_loja:'
    return redirect('pedidos')


@staff_member_required
def admin_produtos(request):
    produtos = Produto.objects.all()
    return render(request, 'admin_loja/produtos.html', {
        'produtos': produtos,
        'total_produtos': produtos.count(),
    })


@staff_member_required
def admin_cadastrar_produto(request):
    if request.method == 'POST':
        nome      = request.POST.get('nome', '').strip()
        categoria = request.POST.get('categoria', '')
        preco     = request.POST.get('preco', '0')
        descricao = request.POST.get('descricao', '')
        novo      = 'novo' in request.POST
        promocao  = 'promocao' in request.POST
        ativo     = 'ativo' in request.POST
        imagem    = request.FILES.get('imagem')

        if not nome or not categoria or not preco:
            messages.error(request, 'Preencha todos os campos obrigatórios.')
        else:
            Produto.objects.create(
                nome=nome,
                categoria=categoria,
                preco=Decimal(preco),
                descricao=descricao,
                novo=novo,
                promocao=promocao,
                ativo=ativo,
                imagem=imagem,
            )
            messages.success(request, f'Produto "{nome}" cadastrado com sucesso!')
            # ✅ CORRIGIDO: redireciona para a loja pública do cliente
            return redirect('produtos_publicos')

    return render(request, 'admin_loja/cadastrar_produto.html')


@staff_member_required
def admin_editar_produto(request, produto_id):
    produto = get_object_or_404(Produto, id=produto_id)

    if request.method == 'POST':
        produto.nome      = request.POST.get('nome', '').strip()
        produto.categoria = request.POST.get('categoria', '')
        produto.preco     = Decimal(request.POST.get('preco', '0'))
        produto.descricao = request.POST.get('descricao', '')
        produto.novo      = 'novo' in request.POST
        produto.promocao  = 'promocao' in request.POST
        produto.ativo     = 'ativo' in request.POST
        if request.FILES.get('imagem'):
            produto.imagem = request.FILES['imagem']
        produto.save()
        messages.success(request, 'Produto atualizado com sucesso!')
        # ✅ CORRIGIDO: sem namespace 'admin_loja:'
        return redirect('admin_produtos')

    return render(request, 'admin_loja/cadastrar_produto.html', {'produto_edit': produto})


@staff_member_required
@require_POST
def admin_deletar_produto(request, produto_id):
    produto = get_object_or_404(Produto, id=produto_id)
    nome = produto.nome
    produto.delete()
    messages.success(request, f'Produto "{nome}" excluído.')
    # ✅ CORRIGIDO: sem namespace 'admin_loja:'
    return redirect('admin_produtos')


# ─────────────────────────────────────────
#  HELPER PIX (BR Code EMV — pybrcode + CRC16 BACEN)
# ─────────────────────────────────────────

def _gerar_payload_pix_brcode(chave: str, nome: str, cidade: str, valor, txid: str) -> str:
    """
    Monta o payload copia-e-cola no padrão EMV do Pix.
    Usa pybrcode (CRC-16-CCITT-FALSE como no Manual do Pix).
    """
    v = Decimal(str(valor)).quantize(Decimal('0.01'))
    pix = Pix()
    pix.setMaiKey(Data(1, str(chave).strip()))
    pix.setMname((nome or 'RECEBEDOR').strip()[:25])
    pix.setMcity((cidade or 'BRASIL').strip()[:15])
    pix.setTamount(float(v))
    tid = str(txid).strip()[:25] or '***'
    pix.setPixID(tid)
    return str(pix)