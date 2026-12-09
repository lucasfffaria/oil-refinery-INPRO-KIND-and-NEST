G_TB90roofH | geometry test (VOID)
c Estudo: co-localizacao SMR (BWR ciclo direto) + refinaria -- N-16
c Geometria generica representativa (nao e um projeto real).
c Unidades: cm, MeV, g/cm3.  Origem: centro da TB no nivel do solo.
c x = eixo do turbogerador, +y = lado da refinaria, z = vertical.
c Cavidade N-16: teto Rv=60 cm, paredes Wv=90 cm (concreto).
c Cobertura TB: 30 cm concreto.  Predio PST: teto Rp=60 cm, paredes Wp=60 cm.
c SENSIBILIDADE: paredes da TB com 90 cm de concreto (ref. 30 cm).
c Gerado por tools/generate_decks.py -- edite la, nao aqui.
c TESTE DE GEOMETRIA: VOID + fonte cobrindo a usina. Nenhuma
c particula pode ser perdida (procure 'lost' no output).
c ================== CELULAS ==================
c  solo (z de -1 a 0 m)
1 3 -1.6 -1 2 -3 imp:p=1
c  ar externo (receptores aqui)
2 1 -0.001205 -1 3 -4 (-5:6:-7:8:-3:9) (-49:50:-51:52:-3:53) imp:p=1
c  fora do mundo
3 0 1:-2:4 imp:p=0
c  paredes da TB (90 cm concreto)
10 2 -2.3 5 -6 7 -8 3 -10 (-11:12:-13:14:-3:10) imp:p=1
c  cobertura da TB (30 cm concreto)
11 2 -2.3 5 -6 7 -8 10 -9 imp:p=1
c  TB inferior (ar)
12 1 -0.001205 11 -12 13 -14 3 -15 imp:p=1
c  piso de operacao (1 m concreto)
13 2 -2.3 11 -12 13 -14 15 -16 imp:p=1
c  salao da turbina (ar)
14 1 -0.001205 11 -12 13 -14 16 -10 (-17:18:-19:20:-16:21) (42:-43:44)
     (46:-47:48) imp:p=1
c  blindagem da cavidade N-16 (paredes Wv, teto Rv)
20 2 -2.3 17 -18 19 -20 16 -21 (-22:23:-24:25:-16:26) imp:p=1
c  ar da cavidade
21 1 -0.001205 22 -23 24 -25 16 -26 (27:-28:29) (32:-33:34) (36:-33:34)
     (38:-22:28) (40:-22:28) imp:p=1
c  carcaca turbina AP
30 4 -7.85 -27 28 -29 (30:-28:29) imp:p=1
c  FONTE: caminho de vapor da turbina AP
31 5 -0.815 -30 28 -29 (31:-28:29) imp:p=1
c  rotor turbina AP
32 4 -7.85 -31 28 -29 imp:p=1
c  casco MSR 1
40 4 -7.85 -32 33 -34 (35:-33:34) imp:p=1
c  casco MSR 2
41 4 -7.85 -36 33 -34 (37:-33:34) imp:p=1
c  FONTE: interior dos 2 MSR
42 6 -0.255 (-35 33 -34):(-37 33 -34) imp:p=1
c  parede MSL 1
50 4 -7.85 -38 22 -28 (39:-22:28) imp:p=1
c  parede MSL 2
51 4 -7.85 -40 22 -28 (41:-22:28) imp:p=1
c  FONTE: vapor nas 2 linhas principais
52 9 -0.037 (-39 22 -28):(-41 22 -28) imp:p=1
c  carcaca turbina BP
60 4 -7.85 -42 43 -44 (45:-43:44) imp:p=1
c  FONTE: interior turbina BP
61 10 -0.102 -45 43 -44 imp:p=1
c  gerador (homogeneizado)
62 7 -3 -46 47 -48 imp:p=1
c  blindagem do predio do PST (paredes Wp, teto Rp)
70 2 -2.3 49 -50 51 -52 3 -53 (-54:55:-56:57:-3:58) imp:p=1
c  ar do predio PST
71 1 -0.001205 54 -55 56 -57 3 -58 (59:-23:60) imp:p=1
c  casco do PST
72 4 -7.85 -59 23 -60 (61:-23:60) imp:p=1
c  FONTE: feixe tubular do PST (vapor nuclear condensando)
73 8 -1.3 -61 23 -60 imp:p=1

1 CZ 250000
2 PZ -100
3 PZ 0
4 PZ 150000
5 PX -3500
6 PX 3500
7 PY -1750
8 PY 1750
9 PZ 2830
10 PZ 2800
11 PX -3410
12 PX 3410
13 PY -1660
14 PY 1660
15 PZ 1200
16 PZ 1300
17 PX -3390
18 PX -810
19 PY -1090
20 PY 1090
21 PZ 2160
22 PX -3300
23 PX -900
24 PY -1000
25 PY 1000
26 PZ 2100
27 C/X 0 1650 150
28 PX -2500
29 PX -1700
30 C/X 0 1650 135
31 C/X 0 1650 50
32 C/X 650 1650 160
33 PX -3100
34 PX -1500
35 C/X 650 1650 156
36 C/X -650 1650 160
37 C/X -650 1650 156
38 C/X 320 1450 28.5
39 C/X 320 1450 25
40 C/X -320 1450 28.5
41 C/X -320 1450 25
42 C/X 0 1650 280
43 PX 200
44 PX 2200
45 C/X 0 1650 276
46 C/X 0 1650 160
47 PX 2400
48 PX 3200
49 PX -1260
50 PX 1260
51 PY 2440
52 PY 3760
53 PZ 1060
54 PX -1200
55 PX 1200
56 PY 2500
57 PY 3700
58 PZ 1000
59 C/X 3100 380 180
60 PX 900
61 C/X 3100 380 174

MODE P
VOID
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
c fonte volumetrica isotropica cobrindo todos os predios
SDEF PAR=2 ERG=1 X=D1 Y=D2 Z=D3
SI1 -4500 4500
SP1 0 1
SI2 -2500 5000
SP2 0 1
SI3 -90 3500
SP3 0 1
F1:P 1
NPS 2000000
PRDMP 2J 1 1

