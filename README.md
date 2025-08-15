# 📞 Attentior – Versão Aprimorada do Modelo *Attentus* 

## 📜 Sobre o Projeto
**Attentior** é uma evolução do modelo **Attentus**, que pertence ao rol de modelos estudados nos cursos de Matemática e Modelagem do [Museu de Matemática Prandiano](https://www.prandiano.com.br). Desenvolvido como projeto final de curso em Modelagem Python **MMAP-1**.  
O objetivo é apresentar uma aplicação de simulação e programação inteira para otimizar a alocação de atendentes em um call center, equilibrando **custo operacional** e **qualidade de atendimento**.

## Projeto Original [Attentus](https://github.com/jasenovski/attentus)


---

## 🎯 Objetivos
1. Calcular a demanda mínima de atendentes por período (Algoritmo NAN).
2. Aplicar um modelo de Programação Inteira (Attentus) para determinar a escala ótima.
3. Fornecer visualizações e uma interface interativa para explorar cenários.

---

## 📐 Etapas do Modelo

### 1️ Algoritmo NAN
Simula a chegada de ligações com base em:
- Distribuição de duração das chamadas.
- Média de ligações por período de 15 minutos.
- Ajuste polinomial para geração de tempos de atendimento.
- Simulação de 96 períodos (dia completo).

**Saída:**  
Tabela com o **Número de Atendentes Necessários (NAN)** para cada período.

---

### 2️ Modelo Attentus → Attentior
Formulação de **Programação Inteira** para minimizar custos respeitando:
- Limite de atendentes disponíveis por regime (NAD).
- Cobertura mínima da demanda (NAN).
- Respeito a turnos homologados (3h, 4h, 6h).

**Diferença da versão original:**  
Inclui os seguintes recursos:
- Numero minumo de atendentes por turno/regime
- Estatisticas de tempo de espera para atendimento
- Graficos para visualização



---

## 🛠️ Ferramentas Utilizadas
- **Python 3.13**
- `pandas` – manipulação de dados
- `numpy` – cálculos numéricos
- `matplotlib` – gráficos
- `pulp` – Programação Inteira
- `openpyxl` – integração com Excel
- `streamlit` – interface interativa

---

