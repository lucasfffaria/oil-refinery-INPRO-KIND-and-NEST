V1_open_point | 6.129 MeV point source, open field
c VERIFICACAO: fonte pontual em campo aberto (ar + solo).
c Compare a componente nao colidida do F5 com exp(-mu R)/(4 pi R^2).
c Rodar com: tasks 20
c ================== CELULAS ==================
c  solo
1 3 -1.6 -1 2 -3 imp:p=1
c  ar (campo aberto)
2 1 -0.001205 -1 3 -4 imp:p=1
c  fora do mundo
3 0 1:-2:4 imp:p=0

1 CZ 250000
2 PZ -100
3 PZ 0
4 PZ 150000

MODE P
c  M1: Ar seco, nivel do mar (PNNL-15870)
M1 6000 -0.000124 7000 -0.755268 8000 -0.231781 18000 -0.012827
c  M2: Concreto comum NIST, 2.30 g/cm3 (PNNL-15870)
M2 1000 -0.022100 6000 -0.002484 8000 -0.574930 11000 -0.015208 12000
     -0.001266 13000 -0.019953 14000 -0.304627 19000 -0.010045 20000
     -0.042951 26000 -0.006435
c  M3: Solo generico, 1.60 g/cm3
M3 1000 -0.010000 8000 -0.510000 11000 -0.010000 12000 -0.012000 13000
     -0.070000 14000 -0.300000 19000 -0.020000 20000 -0.030000 26000
     -0.038000
c  M4: Aco carbono
M4 26000 -0.985000 6000 -0.005000 25000 -0.010000
c  M5: Interior turbina AP homogeneizado (Fe + vapor)
M5 26000 -0.981600 1000 -0.002060 8000 -0.016340
c  M6: Interior MSR / turbina BP homogeneizado (Fe + vapor)
M6 26000 -0.980390 1000 -0.002190 8000 -0.017420
c  M7: Gerador homogeneizado (aco)
M7 26000 -0.985000 6000 -0.005000 25000 -0.010000
c  M8: Feixe tubular do PST homogeneizado (Fe + agua/vapor)
M8 26000 -0.760000 1000 -0.026860 8000 -0.213140
c  M9: Agua / vapor (H2O)
M9 1000 -0.111894 8000 -0.888106
c  M10: Interior turbina BP homogeneizado (Fe + vapor)
M10 26000 -0.980390 1000 -0.002190 8000 -0.017420
c fonte pontual isotropica monoenergetica 6.12863 MeV a 15 m
SDEF PAR=2 ERG=6.12863 POS=0 0 1500
F5:P 0 2500 100 50 0 5000 100 50 0 10000 100 50 0 20000 100 50 0 30000 100 50
     0 50000 100 50 0 70000 100 50 0 100000 100 50 0 150000 100 50
FC5 fluencia [1/cm2 por foton-fonte]; d=2 -> nao colidida
F15:P 0 2500 100 50 0 5000 100 50 0 10000 100 50 0 20000 100 50 0 30000 100
     50 0 50000 100 50 0 70000 100 50 0 100000 100 50 0 150000 100 50
FC15 H*(10) [pSv por foton-fonte]
DE15 LOG 0.010 0.015 0.020 0.030 0.040 0.050 0.060 0.080 0.100 0.150 0.200
     0.300 0.400 0.500 0.600 0.800 1.000 1.500 2.000 3.000 4.000 5.000 6.000
     8.000 10.000
DF15 LOG 0.061 0.83 1.05 0.81 0.64 0.55 0.51 0.53 0.61 0.89 1.2 1.8 2.38 2.93
     3.44 4.38 5.2 6.9 8.6 11.1 13.4 15.5 17.6 21.6 25.6
CUT:P J 0.02
RAND GEN=2
NPS 35255458
PRDMP 2J 1 1

