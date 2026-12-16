"""Portuguese (pt-BR) labels for the dashboard. Analysis code keeps the original English names."""

ACTIVITIES = {
    "Create Purchase Requisition Item": "Criar requisição",
    "Create Purchase Order Item": "Criar pedido",
    "Receive Order Confirmation": "Confirmação do fornecedor",
    "Record Goods Receipt": "Entrada de mercadoria",
    "Record Service Entry Sheet": "Folha de serviço",
    "Record Invoice Receipt": "Lançar fatura",
    "Remove Payment Block": "Remover bloqueio de pagamento",
    "Set Payment Block": "Bloquear pagamento",
    "Clear Invoice": "Pagar fatura",
    "Change Price": "Alterar preço",
    "Change Quantity": "Alterar quantidade",
    "Change Approval for Purchase Order": "Alterar aprovação do pedido",
    "Change Delivery Indicator": "Alterar indicador de entrega",
    "Delete Purchase Order Item": "Excluir item do pedido",
    "Cancel Invoice Receipt": "Cancelar fatura",
    "Cancel Goods Receipt": "Cancelar entrada",
    "Vendor creates invoice": "Fornecedor emite fatura",
    "Vendor creates debit memo": "Fornecedor emite nota de débito",
}

CATEGORIES = {
    "3-way match, invoice before GR": "3 vias, fatura antes da entrada",
    "3-way match, invoice after GR": "3 vias, fatura depois da entrada",
    "2-way match": "2 vias (serviços)",
    "Consignment": "Consignação",
}

# Rule code -> (title, why it matters)
RULES = {
    "R1": ("Fatura com data anterior ao pedido", "Comprou primeiro e criou o pedido depois."),
    "R2": ("Pago sem entrada de mercadoria", "Pagou um item que nunca teve entrada registrada."),
    "R3": ("Pago antes da entrada de mercadoria", "Pagou antes de a mercadoria chegar."),
    "R4": ("Pago sem fatura", "Pagou sem fatura lançada para o item."),
    "R5": ("Preço alterado depois da entrada", "O preço mudou depois da entrega."),
    "R6": ("Fatura antes da entrada onde o sistema bloqueia", "Controle do SAP: deve ser zero."),
}


def activity(name: str) -> str:
    return ACTIVITIES.get(name, name)


def variant(text: str) -> str:
    """Translate an 'A > B > C' variant into 'A → B → C' in Portuguese."""
    return " → ".join(activity(step) for step in text.split(" > "))
