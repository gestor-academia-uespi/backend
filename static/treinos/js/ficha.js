// Montagem da ficha: liga/desliga dias, adiciona/remove exercícios e filtra o catálogo.
(function () {
    document.querySelectorAll('[data-dia]').forEach(function (bloco) {
        var liga = bloco.querySelector('input[type=checkbox][name$="-ativo"]');
        var itens = bloco.querySelector('[data-itens]');
        var modelo = bloco.querySelector('template');
        var total = bloco.querySelector('input[name$="-TOTAL_FORMS"]');

        liga.addEventListener('change', function () {
            bloco.classList.toggle('ligado', liga.checked);
        });

        bloco.querySelector('[data-adicionar]').addEventListener('click', function () {
            var html = modelo.innerHTML.replace(/__prefix__/g, total.value);
            itens.insertAdjacentHTML('beforeend', html);
            total.value = parseInt(total.value, 10) + 1;
        });

        itens.addEventListener('click', function (ev) {
            var botao = ev.target.closest('[data-remover]');
            if (!botao) return;
            var linha = botao.closest('.item-linha');
            var apagar = linha.querySelector('input[type=checkbox][name$="-DELETE"]');
            var salvo = linha.querySelector('input[type=hidden][name$="-id"]');
            if (salvo && salvo.value && apagar) {   // exercício já salvo: marca para apagar
                apagar.checked = true;
                linha.classList.add('removida');
            } else {                                // linha nova: some da tela
                linha.remove();
            }
        });
    });

    var busca = document.getElementById('buscaExercicio');
    if (busca) {
        busca.addEventListener('input', function () {
            var termo = busca.value.trim().toLowerCase();
            document.querySelectorAll('select[name$="-exercicio"] option').forEach(function (op) {
                var mostra = !termo || !op.value || op.selected || op.textContent.toLowerCase().indexOf(termo) !== -1;
                op.hidden = !mostra;
                op.disabled = !mostra;
            });
        });
    }
})();
