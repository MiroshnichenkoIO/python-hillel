document.addEventListener("DOMContentLoaded", function () {
    const clock = document.getElementById("clock");
    const button = document.getElementById("greet");

    function tick() {
        clock.textContent = "Час на сторінці: " + new Date().toLocaleTimeString("uk-UA");
    }

    tick();
    setInterval(tick, 1000);

    button.addEventListener("click", function () {
        const name = document.getElementById("name").value || "друже";
        alert("Привіт, " + name + "!");
    });
});
