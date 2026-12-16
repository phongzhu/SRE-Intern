(() => {
    const form = document.querySelector('[data-resource-editor]');
    const resourceType = form?.elements.namedItem('resource_type');
    const typeDialog = document.querySelector('[data-resource-type-dialog]');
    if (typeDialog) {
        const typeDialogForm = typeDialog?.querySelector('[data-resource-type-form]');
        const typeName = typeDialogForm?.elements.namedItem('name');
        const typeError = typeDialog.querySelector('[data-type-dialog-error]');
        const saveTypeButton = typeDialog.querySelector('[data-save-type]');

        const openTypeButton = document.querySelector('[data-open-type-dialog]');
        const closeTypeButtons = typeDialog.querySelectorAll('[data-close-type-dialog], [data-cancel-type-dialog]');
        openTypeButton.addEventListener('click', () => {
            typeError.hidden = true;
            typeName.value = '';
            typeDialog.showModal();
            typeName.focus();
        });
        closeTypeButtons.forEach((button) => button.addEventListener('click', () => typeDialog.close()));
        typeDialog.addEventListener('click', (event) => {
            if (event.target === typeDialog) typeDialog.close();
        });

        typeDialogForm.addEventListener('submit', async (event) => {
            event.preventDefault();
            typeError.hidden = true;
            saveTypeButton.disabled = true;
            try {
                const csrf = typeDialogForm.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
                const response = await fetch(typeDialogForm.dataset.createTypeUrl, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                        'X-CSRFToken': csrf,
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                    body: new URLSearchParams(new FormData(typeDialogForm)),
                });
                const result = await response.json();
                if (!response.ok) throw new Error(result.error || 'The type could not be saved.');

                if (!resourceType) {
                    if (!result.created) throw new Error('This resource type already exists.');
                    typeDialog.close();
                    window.location.reload();
                    return;
                }

                let option = [...resourceType.options].find((item) => item.value === result.name);
                if (!option) {
                    option = new Option(result.name, result.name);
                    resourceType.add(option);
                }
                option.dataset.contentKind = result.content_kind;
                resourceType.value = result.name;
                updateContentFields();
                typeDialog.close();
                resourceType.focus();
            } catch (error) {
                typeError.textContent = error.message || 'The type could not be saved. Try again.';
                typeError.hidden = false;
            } finally {
                saveTypeButton.disabled = false;
            }
        });
    }

    if (!form) return;

    const audience = form.elements.namedItem('audience');
    const interns = form.querySelector('#mentor-interns');
    if (audience && interns) {
        function syncAudience() {
            interns.hidden = interns.disabled = audience.value !== 'selected';
        }
        audience.addEventListener('change', syncAudience);
        window.addEventListener('pageshow', syncAudience);
        syncAudience();
    }

    const title = form.elements.namedItem('title');
    const submit = form.querySelector('[data-resource-submit]');
    const duplicateWarning = form.querySelector('[data-duplicate-warning]');
    const duplicateLink = form.querySelector('[data-duplicate-link]');
    const currentResourceId = form.dataset.resourceId;
    const sections = form.querySelectorAll('[data-resource-content]');
    const existingResources = [...document.querySelectorAll('[data-existing-resource]')];
    function updateContentFields() {
        const contentKind = resourceType.selectedOptions[0]?.dataset.contentKind || '';
        for (const section of sections) {
            const active = section.dataset.resourceContent === contentKind;
            section.hidden = !active;
            for (const input of section.querySelectorAll('input, textarea')) {
                input.disabled = !active;
            }
        }
    }

    resourceType.addEventListener('change', updateContentFields);
    window.addEventListener('pageshow', updateContentFields);
    updateContentFields();

    function normalizedTitle(value) {
        return value.trim().replace(/\s+/g, ' ').toLocaleLowerCase();
    }

    function updateDuplicateWarning() {
        const titleValue = normalizedTitle(title.value);
        const duplicate = titleValue && existingResources.find((item) => (
            item.dataset.resourceId !== currentResourceId
            && normalizedTitle(item.dataset.resourceTitle) === titleValue
        ));

        duplicateWarning.hidden = !duplicate;
        submit.disabled = Boolean(duplicate);
        if (duplicate) duplicateLink.href = duplicate.dataset.editUrl;
    }

    title.addEventListener('input', updateDuplicateWarning);
    window.addEventListener('pageshow', updateDuplicateWarning);
    updateDuplicateWarning();
})();
