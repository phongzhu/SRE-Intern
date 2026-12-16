(() => {
    const root = document.querySelector('#learning');
    const content = document.querySelector('#learning-content');
    const dialog = document.querySelector('#learning-dialog');
    const notice = document.querySelector('#learning-notice');
    const manager = root.dataset.role === 'Admin';
    const statuses = ['Draft','Published','Archived'];
    const date = value => new Date(value).toLocaleDateString('en-PH',{month:'short',day:'numeric',year:'numeric'});
    const levels = ['Beginner','Intermediate','Advanced'];
    const paths = ['The Basics','Containers Working Together','Production Skills and AWS'];
    const esc = value => String(value ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
    const options = (values,current) => values.map(v => `<option ${current === v ? 'selected' : ''}>${esc(v)}</option>`).join('');
    const actions = (action,label,id='') => `<button type="button" data-action="${action}" data-id="${id}">${label}</button>`;
    const icons = {
        edit:'M15 5l4 4M4 16 17 3a2.8 2.8 0 0 1 4 4L8 20l-5 1z',
        remove:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 4v7m4-7v7',
        up:'M12 20V4m-7 7 7-7 7 7',
        down:'M12 4v16m-7-7 7 7 7-7',
    };
    const icon = name => `<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`;
    const iconButton = (action,name,label,id='',disabled=false) =>
        `<button type="button" class="learn-icon" data-action="${action}" data-id="${id}" title="${esc(label)}" aria-label="${esc(label)}" ${disabled?'disabled':''}>${icon(name)}</button>`;
    const badge = label => `<span class="learn-tag" data-state="${label}">${label}</span>`;
    const external = (url,label) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
    const validURL = value => {
        try { return ['https:','http:'].includes(new URL(value).protocol); } catch { return false; }
    };
    const list = (items,tag='ul') => !items.length ? empty('No items provided yet.') : `<${tag}>${items.map(item => '<li>'+esc(item)+'</li>').join('')}</${tag}>`;
    const platform = {id:1,name:'eTap Intern Sandbox',url:'https://sre-intern-sandbox.etapinc.com/',
        description:'Use the external training platform for hands-on practice, exercise checks and results.',
        instructions:'Use the sign-in details provided by your mentor. Choose your assigned activity by module code.'};

    function seed() {
        const modules = window.sandboxCurriculum.map(([code,title,description,knowledge,tools,a,b,c,d,notes,url],i,rows) => ({
            id:i+1, code,title,description,knowledge,tools,notes,level:levels.find(l => l.startsWith(code[0])),
            overview:description+' Focus on '+a.toLowerCase()+' and '+b.toLowerCase()+'.',
            objectives:['Explain '+a.toLowerCase()+'.','Recognize how '+b.toLowerCase()+' affect the activity.'],
            prerequisites:[i ? rows[i-1][0]+' · '+rows[i-1][1] : 'Review the internship onboarding guide.'],
            concepts:[a,b], commands:[c,d], resources:[url],
            outline:['Review '+knowledge.toLowerCase()+'.','Read the reference on '+a.toLowerCase()+'.','Compare the purposes of '+c.split(' —')[0]+' and '+d.split(' —')[0]+'.',notes],
            checklist:['I reviewed the prerequisites.','I can explain '+a.toLowerCase()+'.','I know when to use '+c.split(' —')[0]+'.','I checked access to '+tools+'.'],
            outcomes:'You can '+description[0].toLowerCase()+description.slice(1)+' You can identify when to use '+d.split(' —')[0]+'.',
            status:'Published',updated:Date.now()-(i+1)*86400000
        }));
        return {modules,links:[platform]};
    }
    // Share the published course across local demo sessions without using a simulated identity.
    const key = 'etap.sandbox.course.v1';
    function load() {
        const course = localStorage.getItem(key);
        if (course) return JSON.parse(course);
        const previous = manager && localStorage.getItem('etap.audience.v1.'+root.dataset.user+'.learning');
        if (!previous) return seed();
        const {modules,links} = JSON.parse(previous);
        // Keep previously restricted guidelines private until an admin republishes them.
        for (const m of modules) {
            if (m.status==='Published' && !['everyone','interns'].includes(m.scope)) m.status='Draft';
        }
        return {modules,links};
    }
    const state = load();
    function save() {
        if (manager) localStorage.setItem(key,JSON.stringify(state));
    }
    if (manager && !localStorage.getItem(key)) save();
    window.addEventListener('storage',event=>{ if(event.key===key) location.reload(); });
    let timer;
    function toast(message) {
        notice.textContent = message;
        clearTimeout(timer);
        timer = setTimeout(() => notice.textContent = '',3000);
    }
    const visible = () => state.modules.filter(m=>manager || m.status==='Published');
    const inLevel = level => visible().filter(m=>m.level===level);
    const ordered = () => levels.flatMap(inLevel);
    let search = '', filter = '';
    const link = m => `<a class="learn-title" href="#guide/${m.id}"><b>${esc(m.code)}</b><span>${esc(m.title)}</span></a>`;
    const panel = (title,body) => `<section class="panel"><h2>${title}</h2>${body}</section>`;
    const empty = text => `<p class="muted">${text}</p>`;
    const section = (title,body) => `<section class="learn-section">${title?`<h3>${title}</h3>`:''}${body}</section>`;

    const progressKey = 'etap.sandbox.selfcheck.v1.';
    const personalKey = progressKey + root.dataset.user;
    const projects = () => ordered().filter(m=>m.status==='Published');
    const readProgress = id => JSON.parse(localStorage.getItem(id) || 'null') || {
        name:root.dataset.name || 'Intern', checks:{}
    };
    if (!manager && !localStorage.getItem(personalKey)) {
        localStorage.setItem(personalKey,JSON.stringify(readProgress(personalKey)));
    }
    const steps = m => m.outline.length ? m.outline : ['Complete the project'];
    function checked(m,record) {
        return steps(m).map((step,i)=>record.checks[m.id]?.[i]===step);
    }
    function projectStatus(m,record) {
        const flags=checked(m,record);
        const done=flags.filter(Boolean).length;
        return {done,total:flags.length,label:done===flags.length?'Completed':done?'In progress':'Not started'};
    }
    function summary(record) {
        const entries=projects().map(m=>projectStatus(m,record));
        const completed=entries.filter(p=>p.label==='Completed').length;
        const active=entries.filter(p=>p.label==='In progress').length;
        const total=entries.length;
        return {completed,active,total,remaining:total-completed-active};
    }
    function meter(done,total) {
        return `<div class="learn-row"><progress aria-label="Self-reported progress" value="${done}" max="${total||1}"></progress><small>${done} / ${total}</small></div>`;
    }
    function adminSummary() {
        const records=Object.keys(localStorage).filter(k=>k.startsWith(progressKey)).map(readProgress);
        const rows=records.map(record=>({...summary(record),name:record.name,updated:record.updated?date(record.updated):'—'}));
        if (!rows.length) {
            const total=projects().length;
            for (const [name,n] of [['Bea Cruz',8],['Paolo Reyes',5],['Luis Tan',2]]) {
                const completed=Math.min(n,total), active=Math.min(1,total-completed);
                rows.push({name,total,completed,active,remaining:total-completed-active,updated:'Sample'});
            }
        }
        content.innerHTML=`<section class="panel reporting-table-card" data-summary>
            <header class="learn-row"><h2>Intern project summary</h2>
                <small>${records.length?'Self-reported progress · This browser':'Sample data · No interns have opened Sandbox yet'}</small></header>
            <div class="reporting-table-scroll" tabindex="0" role="region" aria-label="Intern project summary">
                <table class="reporting-table"><thead><tr><th>Intern</th><th>Projects completed</th><th>In progress</th><th>Not started</th><th>Last self-check</th></tr></thead>
                <tbody>${rows.map(r=>`<tr><th scope="row">${esc(r.name)}</th><td>${meter(r.completed,r.total)}</td><td>${r.active}</td><td>${r.remaining}</td><td>${r.updated}</td></tr>`).join('')}</tbody></table>
            </div></section>`;
    }
    function outline(m) {
        if(manager) return list(m.outline,'ol');
        const flags=checked(m,readProgress(personalKey));
        return `<div data-self-check><div aria-live="polite">${meter(flags.filter(Boolean).length,flags.length)}</div>
            ${steps(m).map((step,i)=>`<label class="learn-check"><input type="checkbox" value="${i}" ${flags[i]?'checked':''}>${esc(step)}</label>`).join('')}
            <small>Self-checks are saved in this browser. External exercise results are separate.</small></div>`;
    }
    window.addEventListener('storage',event=>{
        if(manager && event.key?.startsWith(progressKey) && content.querySelector('[data-summary]')) adminSummary();
    });

    function modules() {
        content.innerHTML = `<div class="panel learn-catalog">
            <div class="learn-filters"><label>Search modules<input type="search" id="learn-search" placeholder="Code, title or topic" value="${esc(search)}"></label>
            <label>Level<select id="learn-level"><option value="">All levels</option>${options(levels,filter)}</select></label></div>
            <div id="learn-list" role="region" tabindex="0" aria-label="Learning modules"></div></div>`;
        document.querySelector('#learn-search').oninput = e => { search = e.target.value; curriculum(); };
        document.querySelector('#learn-level').onchange = e => { filter = e.target.value; curriculum(); };
        curriculum();
    }
    function curriculum() {
        const record=manager ? null : readProgress(personalKey);
        document.querySelector('#learn-list').innerHTML = levels.map((level,i) => {
            if (filter && level !== filter) return '';
            const group = inLevel(level);
            const matches = group.filter(m => [m.code,m.title,m.description,m.tools,...m.concepts].join(' ').toLowerCase().includes(search.trim().toLowerCase()));
            if (!matches.length) return '';
            return `<details open><summary>${level} · ${paths[i]} ${badge(matches.length)}</summary>
                ${matches.map(m => `<div class="learn-row aud-module">${link(m)}
                    <small>Updated ${date(m.updated)}</small>
                    ${badge(manager ? m.status : projectStatus(m,record).label)}
                    ${manager ? `<div class="learn-actions">
                    ${iconButton('up','up','Move '+m.code+' up',m.id,m===group[0])}
                    ${iconButton('down','down','Move '+m.code+' down',m.id,m===group.at(-1))}
                    <a class="learn-icon" href="#edit/${m.id}" title="Edit module" aria-label="Edit ${esc(m.code)}">${icon('edit')}</a></div>` : ''}</div>`).join('')}</details>`;
        }).join('') || empty('No matching modules. Try another search or level.');
    }

    function guide(m) {
        const group = ordered();
        const index = group.indexOf(m);
        const previous = group[index-1], next = group[index+1];
        const arrow = direction => `<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="${direction==='left'?'M20 12H4m7-7-7 7 7 7':'M4 12h16m-7-7 7 7-7 7'}"/></svg>`;
        const back = `<a class="button button-quiet learn-back" href="#modules">${arrow('left')}Back to Learning Modules</a>`;
        const adjacent = (item,forward) => `<a class="button learn-adjacent ${forward?'learn-next-module':'button-quiet'}" href="#guide/${item.id}">
            ${forward?'':arrow('left')}
            <span><small>${forward?'Next':'Previous'} module · ${esc(item.code)}</small>${esc(item.title)}</span>
            ${forward?arrow('right'):''}</a>`;
        content.innerHTML = `<div class="learn-doc">
                <article class="panel">
                <div class="learn-row learn-guide-tools">${back}
                    <div class="learn-actions">${badge(m.level)}${manager ? badge(m.status)+`<a href="#edit/${m.id}">Edit module</a>`+
                    (m.status!=='Archived'?actions('archive','Archive module',m.id):'') : ''}</div>
                </div>
                <header><h1>${esc(m.code)} · ${esc(m.title)}</h1><small>Updated ${date(m.updated)}</small><p>${esc(m.description)}</p></header>
                ${section('Course outline',outline(m))}
                ${section('Module overview',esc(m.overview))}
                ${section('Learning objectives',list(m.objectives))}
                ${section('Prerequisites',list(m.prerequisites))}
                ${section('Required knowledge',esc(m.knowledge))}
                ${section('Tools and technologies',esc(m.tools))}
                ${section('Concepts to study',list(m.concepts))}
                ${section('Important commands',m.commands.map(line => {
                    const [command,...purpose] = line.split(' — ');
                    return `<p><code>${esc(command)}</code> ${esc(purpose.join(' — '))}</p>`;
                }).join(''))}
                ${section('Expected learning outcomes',esc(m.outcomes))}
                <nav class="learn-pager" aria-label="Module navigation">
                    ${previous ? adjacent(previous,false) : back}
                    ${next ? adjacent(next,true) : previous ? back : ''}
                </nav>
                </article>
                <aside>
                ${panel('Guidelines',esc(m.notes))}
                ${panel('Preparation checklist',section('',list(m.checklist)))}
                ${panel('Recommended resources',m.resources.map(url => `<p>${external(url,new URL(url).hostname+new URL(url).pathname)}</p>`).join(''))}
                </aside>
            </div>`;
        const checks=content.querySelector('[data-self-check]');
        if (checks && !manager) checks.onchange=()=>{
            const record=readProgress(personalKey);
            record.checks[m.id]=Array.from(checks.querySelectorAll('input'),(input,i)=>input.checked?steps(m)[i]:null);
            record.updated=Date.now();
            localStorage.setItem(personalKey,JSON.stringify(record));
            const {done,total}=projectStatus(m,record);
            checks.querySelector('[aria-live]').innerHTML=meter(done,total);
        };
        for (const block of content.querySelectorAll('.learn-section, aside .panel')) {
            if (block.childElementCount===1 && block.firstElementChild.matches('h2,h3') && block.textContent.trim()===block.firstElementChild.textContent.trim()) {
                block.insertAdjacentHTML('beforeend',empty('No details provided yet.'));
            }
        }
    }

    function field(name,label,value='',type='text',attrs='') {
        return `<label>${label}${type==='textarea' ? `<textarea name="${name}" rows="3" ${attrs}>${esc(value)}</textarea>` :
            `<input type="${type}" name="${name}" value="${esc(value)}" ${attrs}>`}</label>`;
    }
    const repeatable = {objectives:'Learning objectives',prerequisites:'Prerequisites',concepts:'Concepts to study',
        commands:'Commands and purposes',checklist:'Preparation checklist items',resources:'Learning resources'};
    function item(name,value='') {
        const hint = name==='commands' ? 'Command — purpose' : name==='resources' ? 'https://…' : 'Add an item';
        return `<div class="learn-item"><input type="${name==='resources'?'url':'text'}" name="${name}" aria-label="${repeatable[name] || "Outline step"}" placeholder="${hint}" value="${esc(value)}">${iconButton('remove-item','remove','Remove '+(repeatable[name] || 'outline step')+' entry')}</div>`;
    }
    function editor(m) {
        content.innerHTML = `<header><h1>${m.id?'Edit module':'Add Module'}</h1><p>Set the display order within the chosen level. Save unfinished guides as drafts.</p></header>
            <form class="learn-editor" id="learn-editor">
            ${panel('Module details',`<div class="learn-grid">
                ${field('code','Module code',m.code,'text','required maxlength="16" pattern="[A-Za-z0-9_\\-]+"')}
                ${field('title','Module title',m.title,'text','required maxlength="140"')}
                <label>Learning level<select name="level">${options(levels,m.level)}</select></label>
                ${field('order','Display order',m.order || 1,'number','required min="1"')}
                <label>Publication status<select name="status">${options(statuses,m.status)}</select></label>
                ${field('description','Short description',m.description)}
                </div>${field('overview','Module overview',m.overview,'textarea')}`)}
            ${panel('Course outline',`<fieldset><legend>Outline steps</legend>
                <div>${(m.outline?.length ? m.outline : ['']).map(value=>item('outline',value)).join('')}</div>
                ${actions('add-item','+ Add step','outline')}</fieldset>
                ${field('notes','Guidelines',m.notes,'textarea')}`)}
            ${panel('Learning guide',`<div class="learn-grid">
                ${field('knowledge','Required knowledge',m.knowledge)}${field('tools','Required tools',m.tools)}
                ${Object.entries(repeatable).map(([name,title]) => `<fieldset><legend>${title}</legend>
                    <div>${(m[name]?.length ? m[name] : ['']).map(value=>item(name,value)).join('')}</div>
                    ${actions('add-item','+ Add item',name)}</fieldset>`).join('')}
                ${field('outcomes','Expected learning outcomes',m.outcomes,'textarea')}</div>
                `)}
            <footer class="learn-actions"><a href="#modules">Cancel</a>
                <button class="button" type="submit" value="save">Save module</button>
            </footer></form>`;
        const form = document.querySelector('#learn-editor');
        const el = form.elements;
        function updateOrder() {
            el.order.max = inLevel(el.level.value).filter(row => row.id!==m.id).length+1;
            el.order.value = el.order.max;
        }
        el.level.onchange = updateOrder;
        if (!m.order) updateOrder();
        form.oninput = e => e.target.setCustomValidity('');
        form.onsubmit = async e => {
            e.preventDefault();
            const data = new FormData(form);
            const values = Object.fromEntries(Array.from(data,([k,v])=>[k,v.trim()]));
            for (const name of [...Object.keys(repeatable),'outline']) values[name] = data.getAll(name).map(v=>v.trim()).filter(Boolean);
            values.code = values.code.toUpperCase();
            function invalid(input,text) { input.setCustomValidity(text); input.reportValidity(); }
            if (!values.title) return invalid(el.title,'Enter a title.');
            if (state.modules.some(row=>row.id!==m.id && row.code===values.code)) return invalid(el.code,'Choose a unique code.');
            for (const input of form.querySelectorAll('[name=resources]')) {
                if (input.value && !validURL(input.value)) return invalid(input,'Use an HTTP or HTTPS address.');
            }
            const row = {...m,...values};
            if (row.status==='Published' && !row.outline.length) {
                if (!form.querySelector('[name=outline]')) form.querySelector('[data-id=outline]').click();
                return invalid(form.querySelector('[name=outline]'),'Add a course outline step before publishing.');
            }
            const text = row.title+' · '+row.status;
            const confirmed = window.PortalDialogs ? await window.PortalDialogs.confirm({heading:'Save module?',text}) : window.confirm(text);
            if (!confirmed) return;
            row.updated = Date.now();
            row.id ??= row.updated;
            state.modules = state.modules.filter(old=>old.id!==row.id);
            const before = inLevel(row.level)[Number(row.order)-1];
            state.modules.splice(before ? state.modules.indexOf(before) : state.modules.length,0,row);
            save();
            search = filter = '';
            location.hash = 'guide/'+row.id;
            toast('Module saved.');
        };
    }

    function access() {
        content.innerHTML = `<div class="learn-platforms">${state.links.map(l=>`<article class="panel learn-platform">
            <header class="learn-row"><h2>${esc(l.name)}</h2>
                ${manager?`<div class="learn-actions">${iconButton('edit-link','edit','Edit '+l.name,l.id)}${iconButton('remove-link','remove','Remove '+l.name,l.id)}</div>`:''}
            </header>
            <p>${esc(l.description)}</p>
            ${section('Access instructions',esc(l.instructions))}
            <footer class="learn-row"><small>${esc(new URL(l.url).hostname)}</small>
                <a class="button" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${l.id===1?'Open Sandbox':'Open resource'} ↗</a>
            </footer>
        </article>`).join('') || empty('No training links are available. Contact your mentor.')}</div>`;
    }

    function prompt(title,body,submit,commit) {
        dialog.innerHTML = `<form method="dialog"><h2 id="learning-prompt">${title}</h2>${body}
            <footer class="learn-actions">${actions('cancel','Cancel')}<button class="button">${submit}</button></footer></form>`;
        const form = dialog.querySelector('form');
        form.oninput = e=>e.target.setCustomValidity('');
        form.onsubmit = e => {
            e.preventDefault();
            for (const input of form.querySelectorAll('[required]')) {
                if (!input.value.trim() || (input.type==='url' && !validURL(input.value))) {
                    input.setCustomValidity(input.type==='url'?'Enter an HTTP or HTTPS URL.':'Enter a value.');
                    input.reportValidity();
                    return;
                }
            }
            dialog.close();
            commit(Object.fromEntries(new FormData(form)));
            save();
        };
        dialog.showModal();
    }
    function editLink(l={}) {
        prompt(l.id?'Edit external link':'Add external link',
            field('name','Platform name',l.name,'text','required')+field('url','Platform URL',l.url,'url','required')+
            field('description','Description',l.description,'textarea','required')+field('instructions','Access instructions',l.instructions,'textarea','required'),
            'Save link',values=>{
                if (l.id) Object.assign(l,values);
                else state.links.push({...values,id:Date.now()});
                access();
                toast('Link saved.');
            });
    }

    root.addEventListener('click',e=>{
        const button=e.target.closest('[data-action]');
        if (!button || !manager) return;
        const {action,id}=button.dataset;
        const m=state.modules.find(row=>row.id===Number(id));
        const l=state.links.find(row=>row.id===Number(id));
        if (['up','down','archive'].includes(action) && !m) return;
        switch(action) {
            case 'add-item': {
                const group = button.previousElementSibling;
                group.insertAdjacentHTML('beforeend',item(id));
                group.lastElementChild.querySelector('input').focus();
                break;
            }
            case 'remove-item': {
                const row=button.parentElement;
                row.remove();
                break;
            }
            case 'up': case 'down': {
                const group=inLevel(m.level);
                const other=group[group.indexOf(m)+(action==='up'?-1:1)];
                if(!other) break;
                const a=state.modules.indexOf(m), b=state.modules.indexOf(other);
                [state.modules[a],state.modules[b]]=[other,m];
                save(); curriculum(); toast('Display order updated.');
                break;
            }
            case 'archive':
                prompt('Archive module?',`<p>${esc(m.title)} will leave the curriculum.</p>`,'Archive',()=>{
                    m.status='Archived';m.updated=Date.now();
                    location.hash='modules';
                    toast('Module archived.');
                });
                break;
            case 'add-link': editLink(); break;
            case 'edit-link': editLink(l); break;
            case 'remove-link': prompt('Remove external link?',`<p>${esc(l.name)}</p>`,'Remove',()=>{
                state.links=state.links.filter(row=>row!==l);
                access();toast('Link removed.');
            }); break;
            case 'cancel': dialog.close(); break;
        }
    });

    function render() {
        const [route,arg] = location.hash.slice(1).split('/');
        const page = (['access','new','edit','guide'].includes(route) || (manager && route==='summary')) ? route : 'modules';
        const m = visible().find(row=>row.id===Number(arg));
        if (dialog.open) dialog.close();
        const active = ['access','summary'].includes(page) ? page : 'modules';
        for (const a of root.querySelectorAll('.reporting-tabs a')) {
            if (a.hash==='#'+active) a.setAttribute('aria-current','page');
            else a.removeAttribute('aria-current');
        }
        if (manager) {
            root.querySelector('[href="#new"]').hidden = page!=='modules';
            root.querySelector('[data-action="add-link"]').hidden = page !== 'access';
        }
        if (page==='summary') adminSummary();
        else if (page==='access') access();
        else if (page==='guide' && m) guide(m);
        else if (page==='new' && manager) editor({level:levels[0],status:'Draft'});
        else if (page==='edit' && m && manager) editor({...m,order:inLevel(m.level).indexOf(m)+1});
        else {
            if (!content.querySelector('.learn-doc')) {
                filter=levels.includes(arg)?arg:'';
                search='';
            }
            modules();
        }
        document.title=(content.querySelector('h1')?.textContent || root.querySelector('[aria-current=page]').textContent+' · Sandbox')+' | SRE Intern Portal';
        window.scrollTo(0,0);
    }
    window.addEventListener('hashchange',render);
    window.addEventListener('pageshow',e=>{if(e.persisted) location.reload();});
    render();
})();
