let track_fields = []

// Functions to enable validation for navigating away from page when there are unsaved changes
// To use these functions, add the following to the template. It trys running the add function every 500ms until it is
// defined, then stops. This is needed because the script is loaded with defer, so it is not available until
// after the page is rendered.
//
// <xpath expr="//head/scripts" position="after">
//     <script type="text/javascript">
//         var refreshLoop = setInterval(()=> {
//             try {
//                 addPageExitValidation(['name', 'business_activity']);
//                 clearInterval(refreshLoop);
//             } catch (e) {
//                 console.log('waiting for addPageExitValidation to be defined');
//             }
//         }
//         ,500);
//     </script>
// </xpath>

function updateField(field_id) {
    console.log('update field ' + field_id);
    track_fields.push({field_id, value: true});
}

const beforeUnloadListener = (event) => {
    // if any field in track_fields is true, then prevent page exit
    for (let track_field of track_fields) {
        if (track_field.value) {
            event.preventDefault();
            return (event.returnValue = "");
        }
    }
};

function removePageExitValidation() {
    console.log('removePageExitValidation');
    window.removeEventListener('beforeunload', beforeUnloadListener)
}

function addPageExitValidation(field_ids = []) {
    console.log('addPageExitValidation');
    for (let field_id of field_ids) {
        document.getElementById(field_id).addEventListener('change', () => {
            updateField(field_id);
        });
    }
    window.addEventListener('beforeunload', beforeUnloadListener);
}
