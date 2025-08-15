import streamlit as st
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg", force=True)
import matplotlib.pyplot as plt

from pulp import LpStatus
from utilidades.utils import (gerar_tabela_nan,
                              ajusta_polinomio,
                              encontra_divisores, 
                              lista_turnos_possiveis,
                              gera_tabelas,
                              gera_resultados)

from modelo.attentus import attentus


def barras_empilhadas_wrap(df_resultados, div_minutos=15):
    df = df_resultados.copy()
    df['inicio'] = pd.to_datetime(df['inicio'], format='%H:%M:%S', errors='coerce')
    df = df[df['valor'] > 0].dropna(subset=['inicio']).reset_index(drop=True)

    base_day = df['inicio'].dt.normalize().min()
    day_end  = base_day + pd.Timedelta(hours=24)

    # interpreta só o horário e cria duas versões: hoje e ontem
    df['hora'] = df['inicio'].dt.time
    def to_ts(h, day):
        return day + pd.Timedelta(hours=h.hour, minutes=h.minute, seconds=h.second)
    df_today = df.assign(inicio=df['hora'].apply(lambda h: to_ts(h, base_day)))
    df_yday  = df.assign(inicio=df['hora'].apply(lambda h: to_ts(h, base_day - pd.Timedelta(days=1))))
    df_all   = pd.concat([df_today, df_yday], ignore_index=True)

    # slots com a frequência pedida (NÃO fixo em 15)
    slots = pd.date_range(base_day, day_end, freq=f'{div_minutos}min', inclusive='left')

    # expande cada linha pelos slots em que fica ativa
    rows = []
    step = pd.Timedelta(minutes=div_minutos)
    for _, r in df_all.iterrows():
        start = r['inicio']
        end   = r['inicio'] + pd.to_timedelta(r['regime'], unit='h')

        # recorta na janela do dia
        if end <= base_day or start >= day_end:
            continue
        start = max(start, base_day)
        end   = min(end, day_end)

        # discretiza nos slots de div_minutos
        n = int(np.ceil((end - start) / step))
        active = [start + i*step for i in range(n)]
        for t in active:
            # só conta se o slot está dentro da grade construída
            if t in slots:
                rows.append({'tempo': t, 'regime': int(r['regime']), 'valor': float(r['valor'])})

    # agrega e garante índice completo = todos os slots
    df_slots = pd.DataFrame({'tempo': slots})
    df_rows  = pd.DataFrame(rows)
    if df_rows.empty:
        # evita erro se não tiver linhas ativas
        fig, ax = plt.subplots(figsize=(16, 5))
        ax.text(0.5, 0.5, 'Sem dados para plotar', ha='center', va='center', transform=ax.transAxes)
        ax.axis('off')
        return fig

    df_pivot = (df_rows
                .groupby(['tempo','regime'], as_index=False)['valor'].sum()
                .pivot_table(index='tempo', columns='regime', values='valor',
                             aggfunc='sum', fill_value=0)
                .reindex(df_slots['tempo'])  # garante a grade completa
                .fillna(0))

    # ordena colunas por regime
    df_pivot = df_pivot.reindex(sorted(df_pivot.columns), axis=1)

    # plot
    fig, ax = plt.subplots(figsize=(16, 5))
    df_pivot.plot(kind='bar', stacked=True, width=0.9, ax=ax)

    ax.set_xlabel(f"Horário (a cada {div_minutos} min)")
    ax.set_ylabel("Número de atendentes (soma simultânea)")
    ax.set_title("Atendentes simultâneos por regime — com carry-over da noite anterior")

    # ticks e labels conforme a densidade de slots
    total = len(df_pivot.index)
    # tenta manter ~12 rótulos no eixo
    step_idx = max(1, total // 12)
    idx = np.arange(0, total, step_idx)
    labels = [df_pivot.index[i].strftime("%H:%M") for i in idx]
    ax.set_xticks(idx, labels, rotation=0)

    plt.tight_layout()
    return fig


def main():
    st.title("Attentior")
    st.sidebar.title("Configurações")

    qtd_horas_total = st.sidebar.number_input(
        "Quantidade de horas totais do dia para trabalhar",
        min_value=1, max_value=24, value=24, step=1)
    
    st.sidebar.divider()
    # ---------------------------------------------------------------------------------

    colunas = st.sidebar.columns(2)
    hora_inicial = colunas[0].number_input(
        "Hora inicial do dia (0-23)",
        min_value=0, max_value=23, value=0, step=1)

    minuto_inicial = colunas[1].number_input(
        "Minuto inicial do dia (0-59)",
        min_value=0, max_value=59, value=0, step=1)
    
    st.sidebar.divider()
    # ---------------------------------------------------------------------------------

    qtd_dias_total = qtd_horas_total / 24
    qtd_minutos_total = qtd_horas_total * 60

    divisores = encontra_divisores(qtd_minutos_total)
    minutos_dividir = st.sidebar.selectbox(
        "Dividir o dia em quantos minutos?",
        options=divisores,
        index=divisores.index(15) if 15 in divisores else 0
    )

    st.sidebar.divider()
    # ---------------------------------------------------------------------------------

    turnos_possiveis = lista_turnos_possiveis(
        horas_minimas=1,
        horas_maximas=qtd_horas_total,
        minutos_dividir=minutos_dividir)
    
    dict_turnos_possiveis = {}
    for turno in turnos_possiveis:
        horas = int(turno)
        minutos = int((turno - horas) * 60)
        dict_turnos_possiveis[f"{horas:02}h{minutos:02}"] = turno
    
    qtd_turnos = st.sidebar.number_input(
        "Quantidade de turnos possíveis",
        min_value=1, max_value=5,
        value=3, step=1)
    
    turnos = []
    encargos = []
    for i in range(qtd_turnos):

        colunas = st.sidebar.columns(2)

        turno = colunas[0].selectbox(
            f"Turno {i + 1}",
            options=list(dict_turnos_possiveis.keys()),
            index=i)
        
        encargo = colunas[1].number_input(
            f"Encargo do turno {i + 1}",
            min_value=0.0, max_value=1000.0,
            value=540.0, step=0.1)

        turnos.append(dict_turnos_possiveis[turno])
        encargos.append(encargo)

    st.sidebar.divider()
    # ---------------------------------------------------------------------------------

    tempo_descanso = st.sidebar.number_input(
        "Tempo de descanso entre atendimentos (segundos)",
        min_value=0, max_value=1000, value=0, step=1)
    
    tempo_maximo_espera = st.sidebar.number_input(
        "Tempo máximo de espera para atendimento (segundos)",
        min_value=0, max_value=1000, value=10, step=1)
    
    grau_polinomio = st.sidebar.number_input(
        "Grau do polinômio para o modelo de previsão",
        min_value=1, max_value=10, value=2, step=1)

    st.sidebar.divider()
    # ---------------------------------------------------------------------------------

    df_nad, df_tabela_ligantes_vazia = gera_tabelas(qtd_horas_total, minutos_dividir,
                    hora_inicial, minuto_inicial,
                    turnos, encargos)
        
    # print(tabulate(df_nad, headers='keys', tablefmt='psql'))
    # print("-" * 100)
    # print(tabulate(df_tabela_ligantes, headers='keys', tablefmt='psql'))

    st.sidebar.download_button(
        label="Download df_tabela_ligantes vazia",
        data=df_tabela_ligantes_vazia.to_csv(index=False).encode('utf-8'),
        file_name='df_tabela_ligantes.csv',
        mime='text/csv'
    )

    # importar o arquivo excel usando o streamlit e transformando em dataframe
    uploaded_file_duracoes = \
        st.sidebar.file_uploader("Carregar arquivo de durações preenchidas", 
                                 type=["csv", "xlsx"])
    if uploaded_file_duracoes is not None:
        df_duracoes = pd.read_excel(uploaded_file_duracoes)
    
    uploaded_file_ligantes = \
        st.sidebar.file_uploader("Carregar arquivo com número médio de ligantes preenchidas", 
                                 type=["csv", "xlsx"])
    if uploaded_file_ligantes is not None:
        df_tabela_ligantes = pd.read_excel(uploaded_file_ligantes)

    st.sidebar.divider()
    # ---------------------------------------------------------------------------------

    # botao = st.sidebar.button("Testar grau")

    # if botao and uploaded_file_duracoes:
    #     fig = ajusta_polinomio(df_duracoes, grau_polinomio)
    #     st.pyplot(fig)

    opcao = st.sidebar.segmented_control(
        options=["Ajustar Polinômio", "Rodar Modelo"],
        label="Escolha uma opção",
        default="Rodar Modelo",
        selection_mode="single"
    )

    print(f"Opção selecionada: {opcao}")

    botao = st.sidebar.button("Avançar")

    if opcao == "Ajustar Polinômio" and botao and uploaded_file_duracoes:
        fig = ajusta_polinomio(df_duracoes, grau_polinomio)
        st.pyplot(fig)
    elif opcao == "Rodar Modelo" and botao and \
        uploaded_file_ligantes and uploaded_file_duracoes:
        
        coluna_nan = gerar_tabela_nan(df_tabela_ligantes=df_tabela_ligantes,
                                  df_duracoes= df_duracoes,
                                  tempo_maximo_espera=tempo_maximo_espera,
                                  tempo_descanso=tempo_descanso,
                                  g=grau_polinomio)
        
        df_tabela_ligantes["nan"] = coluna_nan

        prob = attentus(df_nan=df_tabela_ligantes,
                        df_nad=df_nad,
                        minutos_dividir=minutos_dividir)
        
        status = LpStatus[prob.status]

        if status != "Optimal":
            st.error(f"Erro ao resolver o modelo: {status}")
            return
        
        regimes = df_nad["regime"].to_dict()
        inicios = df_tabela_ligantes["hora_inicio"].to_dict()

        df_resultados = gera_resultados(prob, regimes, inicios)
        df_resultados_pivotado = df_resultados.pivot_table(index="inicio",
                                                            columns="regime",
                                                            values="valor")
        df_totais = df_resultados_pivotado.sum(axis=0)

        st.dataframe(df_resultados_pivotado)
        st.dataframe(df_totais.reset_index(name='Total de Atendentes'), 
                     hide_index=True)
        st.success(f"Custo Total: R$ {prob.objective.value():,.2f}")
        fig = barras_empilhadas_wrap(df_resultados, minutos_dividir)
        st.pyplot(fig)



if __name__ == "__main__":
    main()