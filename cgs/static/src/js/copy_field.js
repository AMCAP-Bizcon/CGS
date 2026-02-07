function copyToClipboard(name) {
    var element = document.getElementsByName(name)[0];
    var text = '';
    // Get innerText if the widget is on readonly mode,
    // else get the input value for char or text fields in edit mode.
    text = element.innerText || element.value || '';
    // Get the inner input value for many2one fields if the widget is on edit mode.
    if (!text) {
        var input = element.getElementsByTagName("input")[0];
        if (input) {
            text = input.value || '';
        }

    }
    navigator.clipboard.writeText(text).then(function() {
      return;
    }, function(err) {
      console.error('Async: Could not copy text: ', err);
    });
}