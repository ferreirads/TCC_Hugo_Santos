# Avisos de terceiros

Este pacote usa material do SimSES, distribuído sob a licença BSD 3-Clause. As licenças estão
reproduzidas abaixo, como elas exigem.

## SimSES em MATLAB, referência [22]

Usado em `modelo/celula.py`: a tabela de eficiência da célula
(`03_TechParameters/CLFP_Sony_US26650_Experiment_Efficiency.mat`), as tabelas de resistência
interna e os parâmetros térmicos (`03_TechParameters/CLFP_Sony_US26650_Experiment_OCV_R.mat`).
Em `validacao/dados/ocv_sony_us26650.csv`: a curva de tensão de circuito aberto (campo `SOC_Uocv`
do mesmo arquivo), usada só na prova v3 da pasta `validacao/`; o modelo do artigo não a usa.
Os algoritmos de detecção de meios ciclos, do modelo térmico e do acoplamento do
envelhecimento foram reescritos em Python a partir dos arquivos citados em cada módulo.
Obtido em https://mediatum.ub.tum.de/1401541 (DOI 10.14459/2017mp1401541).

```
BSD 3-Clause License

Copyright (c) 2017, Nam Truong, Maik Naumann, Technical University of Munich
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

* Neither the name of the copyright holder nor the names of its
  contributors may be used to endorse or promote products derived from
  this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## SimSES em Python, referência [29]

Usado em `modelo/operacao.py` (a regra 4, reescrita a partir de
`simses/logic/energy_management/strategy/basic/peak_shaving_perfect_foresight.py`) e em
`tests/test_simses_literal.py`, que contém uma cópia da classe `PeakEnergyForecaster` desse
arquivo para conferência. `validacao/v4_regras.py` contém uma cópia do método `next` da classe
`SimplePeakShaving` (`simses/logic/energy_management/strategy/basic/peak_shaving_simple.py`), e
`validacao/v1_simses_envelhecimento.py` importa as classes do SimSES, que o usuário baixa à parte.

```
BSD 3-Clause License

Copyright (c) 2023,
Chair of Electrical Energy Storage Technology | TUM School of Engineering and Design | Technical University of Munich
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

* Neither the name of the copyright holder nor the names of its
  contributors may be used to endorse or promote products derived from
  this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
