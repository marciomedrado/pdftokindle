# 📖 PDFtoKindle

Serviço web de conversão de **PDF para EPUB 3.0** com acessibilidade completa, ideal para leitura em Kindle e outros e-readers.

## ✨ Funcionalidades

- **Conversão PDF → EPUB 3.0** com reflow de texto
- **Marcação semântica** automática (H1, H2, H3, parágrafos, listas)
- **Acessibilidade** conforme eMAG (alt text, navegação por cabeçalhos, aria labels)
- **Prévia editável** antes da exportação final
- **Sistema de usuários** com login e registro
- **Sistema de créditos** (R$ 0,10 por página)
- **Painel administrativo** com gerenciamento de usuários e créditos
- **Extração de imagens** com campos para texto alternativo e descrição longa

## 🚀 Início Rápido

### Pré-requisitos
- Python 3.9 ou superior
- pip (gerenciador de pacotes Python)

### Instalação

1. Clone o repositório:
```bash
git clone https://github.com/marciomedrado/pdftokindle.git
cd pdftokindle
```

2. Crie um ambiente virtual (recomendado):
```bash
python -m venv venv
venv\Scripts\activate  # Windows
```

3. Instale as dependências:
```bash
pip install -r requirements.txt
```

4. Configure o arquivo `.env` (já incluído com valores padrão):
```env
SECRET_KEY=sua-chave-secreta
SUPERADMIN_EMAIL=marciomedrado@gmail.com
SUPERADMIN_PASSWORD=superadmin
CREDIT_COST_PER_PAGE=0.10
INITIAL_CREDITS=10
```

5. Execute o aplicativo:
```bash
python app.py
```

Ou simplesmente **dê clique duplo em `run.bat`**.

### Acesso
- **URL**: http://localhost:5000
- **SuperAdmin**: marciomedrado@gmail.com / superadmin

## 💰 Sistema de Créditos

| Ação | Custo |
|------|-------|
| Conversão por página | R$ 0,10 |
| Créditos iniciais (novo usuário) | R$ 10,00 |
| SuperAdmin | Ilimitado |

## 📁 Estrutura do Projeto

```
PDFtoKindle/
├── app.py              # Aplicação principal Flask
├── config.py           # Configurações
├── models.py           # Modelos do banco de dados
├── auth.py             # Autenticação (login/registro)
├── converter.py        # Motor de conversão PDF→EPUB
├── credits.py          # Sistema de créditos
├── requirements.txt    # Dependências
├── .env                # Variáveis de ambiente
├── .gitignore          # Arquivos ignorados
├── run.bat             # Executável Windows
├── static/css/         # Estilos
└── templates/          # Templates HTML
```

## ♿ Acessibilidade (EPUB 3.0)

O EPUB gerado inclui:
- **Marcação semântica**: títulos hierárquicos (H1-H3), parágrafos, listas
- **Alt text**: campo editável para todas as imagens
- **Descrição longa**: campo para descrições detalhadas de figuras
- **Navegação**: índice navegável (TOC) com todos os cabeçalhos
- **ARIA labels**: atributos de acessibilidade em seções e figuras
- **Metadados de acessibilidade**: schema.org accessMode e accessibilitySummary
- **Reflow**: texto reflui para qualquer tamanho de fonte/tela
- **Idioma**: marcação de idioma pt-BR

## 🛡️ Segurança

- Senhas hasheadas com Werkzeug
- Proteção CSRF integrada ao Flask
- Validação de uploads (apenas PDF)
- Controle de acesso por roles (user/admin/superadmin)
- Sessões seguras

## 📝 Licença

Este projeto é proprietário. Todos os direitos reservados.

---

Desenvolvido com ❤️ para acessibilidade digital.
