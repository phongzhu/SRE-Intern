// Browser-only prototype. These identities and rules are not authorization.
(() => {
    const host = document.querySelector('[data-audience-demo]');
    if (!host) return;
    const esc = value => String(value ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
    const people = [
        ['a1','Ana Santos','Admin'], ['a2','Rafael Lim','Admin'],
        ['m1','Mika Reyes','Mentor'], ['m2','Carlo Diaz','Mentor'],
        ['i1','Bea Cruz','Intern','m1','2026 A'], ['i2','Paolo Reyes','Intern','m1','2026 B'],
        ['i3','Luis Tan','Intern','m2','2026 A'], ['i4','Nina Garcia','Intern','m2','2026 B'],
        ['i5','Sam Flores','Intern','m1','2026 A'], ['i6','Jessa Ong','Intern','m2','2026 B'],
    ].map(([id,name,role,mentor,batch])=>({id,name,role,mentor,batch}));
    const person = id => people.find(p=>p.id===id);
    const key = 'etap.audience.v1.'+host.dataset.user;
    const previews = host.id==='learning' ? people.filter(p=>p.role!=='Mentor') : people;
    const selectedId = host.dataset.role==='Admin' ? sessionStorage.getItem(key) : null;
    const me = previews.find(p=>p.id===selectedId) || previews.find(p=>p.role===host.dataset.role) || previews[0];
    const admin = me.role==='Admin', mentor = me.role==='Mentor';
    const labels = {everyone:'Everyone',mentors:'Mentors Only',interns:'Interns Only',staff:'Selected Mentors',
        students:'Selected Interns',custom:'Custom Audience',private:'Admin Only',mine:'All My Assigned Interns',assigned:'Selected Assigned Interns'};
    const statuses = ['Draft','Published','Archived'];
    const targeted = ['staff','students','custom','assigned'];
    const batches = [...new Set(people.map(p=>p.batch).filter(Boolean))];
    const choices = (values,current) => values.map(v=>`<option value="${esc(v)}" ${current===v?'selected':''}>${esc(v)}</option>`).join('');
    const author = row => person(row.author).name+' · '+person(row.author).role;
    const manage = row => admin || (mentor && row.author===me.id);
    const recipients = row => people.filter(p=>{
        if (p.role==='Admin') return false;
        const intern = p.role==='Intern';
        const selected = row.ids?.includes(p.id);
        switch(row.scope) {
            case 'everyone': return true;
            case 'mentors': return !intern;
            case 'interns': return intern;
            case 'staff': return !intern && selected;
            case 'students': return intern && selected;
            case 'custom': return selected;
            case 'mine': return p.mentor===row.author;
            case 'assigned': return p.mentor===row.author && selected;
            default: return false;
        }
    });
    const receives = (row,p=me) => row.status==='Published' && recipients(row).some(r=>r.id===p.id);
    const visible = row => manage(row) || receives(row);
    const tabs = kind => admin ? [] : mentor ? [kind+' Library','My '+kind+'s'] : ['All '+kind+'s','General '+kind+'s','From My Mentor'];
    const inTab = (row,index) => {
        if (admin) return true;
        if (mentor) return index===1 ? manage(row) : receives(row);
        return receives(row) && (!index || (index===2 ? row.author===me.mentor : person(row.author).role==='Admin'));
    };
    const sample = [
        ['Linux command reference','Guide','Linux','a1','everyone',[],'A quick reference for shell navigation, files and permissions.','https://www.gnu.org/software/coreutils/manual/'],
        ['Mentor onboarding checklist','Document','Onboarding','a2','mentors',[],'Review the learning plan and set up weekly check-ins.'],
        ['First week handbook','Document','Onboarding','a1','interns',[],'Set up your workspace and record your first learning goals.'],
        ['Review rubric','Guide','Mentoring','a2','staff',['m1'],'Use these criteria when reviewing the weekly reflection.'],
        ['Container study notes','Guide','Containers','a1','students',['i1','i3'],'Review the container lifecycle before the next workshop.'],
        ['Observability workshop','Link','Monitoring','a2','custom',['m2','i2','i4'],'Workshop reading on metrics and traces.','https://opentelemetry.io/docs/'],
        ['Coordinator planning notes','Document','Mentoring','a1','private',[],'Upcoming training dates and staffing notes.'],
        ['Weekly reflection template','Document','Onboarding','m1','mine',[],'Summarize what you learned, blockers and questions.'],
        ['Linux practice guide','Guide','Linux','m1','assigned',['i1'],'Review file permissions with your mentor.'],
        ['Metrics reading list','Guide','Monitoring','m2','assigned',['i4'],'Read about monitoring and basic dashboards.'],
        ['Logging workshop','Guide','Monitoring','m1','mine',[],'Workshop outline.','','Draft'],
        ['Previous orientation','Document','Onboarding','a1','everyone',[],'Earlier onboarding materials.','','Archived']
    ].map(([title,type,category,author,scope,ids,description,url='',status='Published'],i)=>
        ({id:i+1,title,type,category,author,scope,ids,description,url,status,updated:Date.now()-86400000*i}));
    const read = (part,fallback) => JSON.parse(localStorage.getItem(key+part) || 'null') ?? fallback;
    const write = (part,value) => localStorage.setItem(key+part,JSON.stringify(value));
    const resources = read('.resources',sample);
    if (!localStorage.getItem(key+'.resources')) write('.resources',resources);
    const incompatible = (module,resource) => !resource || resource.status!=='Published' ||
        recipients(module).some(p=>!receives(resource,p)) ||
        (person(module.author).role==='Mentor' && resource.author!==module.author && !receives(resource,person(module.author)));
    const notice = document.createElement('div');
    notice.className='aud-notice';
    notice.setAttribute('role','status');
    document.body.append(notice);
    let timer;
    function toast(text) {
        notice.textContent=text;
        clearTimeout(timer);
        timer=setTimeout(()=>notice.textContent='',3500);
    }
    const ask = (heading,text) => window.PortalDialogs ? window.PortalDialogs.confirm({heading,text}) : Promise.resolve(window.confirm(text));
    if (host.dataset.role === 'Admin') {
        const bar = document.createElement('div');
        bar.className='aud-bar';
        bar.innerHTML=`<label>Preview as <select>${previews.map(p=>`<option value="${p.id}" ${p===me?'selected':''}>${p.name} · ${p.role}${p.batch?' · '+p.batch:''}</option>`).join('')}</select></label>`;
        host.querySelector('.reporting-tabs').after(bar);
        bar.querySelector('select').onchange=e=>{
            sessionStorage.setItem(key,e.target.value);
            location.reload();
        };
    }
    function notify(kind,row,old) {
        if(row.status!=='Published') return;
        const ids=recipients(row).filter(p=>!old || !receives(old,p)).map(p=>p.id);
        if(!ids.length) return;
        write('.notes',[{kind,id:row.id,ids},...read('.notes',[])].slice(0,80));
        toast('Shared with '+ids.length+' recipient'+(ids.length===1?'':'s')+'.');
    }
    window.addEventListener('storage',e=>{
        if([key+'.learning',key+'.resources'].includes(e.key)) location.reload();
    });
    const date = value => new Date(value).toLocaleDateString('en-PH',{month:'short',day:'numeric',year:'numeric'});
    const eye = '<svg width="16" height="16" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M2 12Q12 -3 22 12Q12 27 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>';
    const tag = row => `<span class="aud-tag">${eye}${labels[row.scope]}</span>`;
    function picker(node,row,status,modules=false) {
        const allowed = admin ? Object.keys(labels).slice(0,7) : ['mine','assigned'];
        if(admin && ['mine','assigned'].includes(row.scope)) allowed.push(row.scope);
        const scope=allowed.includes(row.scope)?row.scope:admin?'everyone':'assigned';
        const selected=new Set(row.ids || []);
        const links=new Set(row.refs || []);
        const available=resources.filter(r=>visible(r) && r.status==='Published');
        const mentors=people.filter(p=>p.role==='Mentor' && (admin || p===me));
        node.className='aud-picker panel';
        node.innerHTML=`<div><h2>Visibility &amp; Access</h2>
            <label>Audience<select data-scope>${allowed.map(k=>`<option value="${k}" ${scope===k?'selected':''}>${labels[k]}</option>`).join('')}</select></label>
            <div data-lists></div>
            ${modules?`<details class="aud-links" ${links.size?'open':''}><summary>Link portal resources</summary><div>${available.map(r=>`<label class="aud-check"><input type="checkbox" data-ref="${r.id}" ${links.has(r.id)?'checked':''}>${esc(r.title)} · ${labels[r.scope]}</label>`).join('') || 'No published resources'}</div></details>`:''}
            </div><aside aria-live="polite"></aside>`;
        const scopeInput=node.querySelector('[data-scope]');
        function value() {
            const data={author:row.author||me.id,scope:scopeInput.value,ids:[...selected],status:status.value};
            data.ids=targeted.includes(data.scope)?recipients(data).map(p=>p.id):[];
            if(modules) data.refs=[...links];
            return data;
        }
        function refresh() {
            const data=value(), users=recipients(data);
            const invalid=targeted.includes(data.scope) && !users.length;
            const bad=[...links].map(id=>resources.find(r=>r.id===id)).filter(r=>incompatible(data,r));
            const preview=node.querySelector('aside');
            const count=role=>users.filter(p=>p.role===role).length;
            const line=(label,v)=>`<div><span>${label}</span><strong>${v}</strong></div>`;
            preview.innerHTML=`<h2>Access preview</h2>${line('Publication status',data.status)}${line('Administrators','All')}
                ${['Mentor','Intern'].map(role=>line(role+'s',data.status==='Published' && count(role)?'Yes · '+count(role):'No')).join('')}
                ${line('Intended recipients',users.length)}
                <p>${users.map(p=>p.name).join(', ')}</p>
                ${data.status!=='Published'?'<small>Only administrators and the creator can manage unpublished content.</small>':''}
                ${invalid?'<p role="alert">Select at least one recipient before publishing.</p>':''}
                ${bad.length?`<p role="alert">Some recipients cannot open ${bad.map(r=>r && visible(r)?esc(r.title):'an unavailable resource').join(', ')}. Remove the link or change the audience.</p>`:''}`;
            if(bad.some(r=>!r || !available.includes(r))) {
                const clear=document.createElement('button');
                clear.type='button';clear.textContent='Remove unavailable links';
                clear.onclick=()=>{for(const id of links) if(!available.some(r=>r.id===id)) links.delete(id);refresh();};
                preview.append(clear);
            }
            return !invalid && !bad.length;
        }
        function list(role) {
            const intern=role==='Intern';
            const pool=people.filter(p=>p.role===role && (admin || p.mentor===me.id));
            const area=document.createElement('section');
            area.innerHTML=`<header><strong>${role}s</strong><small></small></header>
                <div class="aud-search"><input type="search" aria-label="Search ${role}s" placeholder="Search ${role.toLowerCase()}s">
                ${intern?`<select aria-label="Batch"><option value="">All batches</option>${choices(batches)}</select>
                <select aria-label="Assigned mentor">${admin?'<option value="">All mentors</option>':''}${mentors.map(p=>`<option value="${p.id}">${p.name}</option>`).join('')}</select>`:''}</div>
                <header><button type="button">Select all</button><button type="button">Clear selection</button></header><div class="aud-options"></div>`;
            const [batch,owner]=area.querySelectorAll('select');
            const query=area.querySelector('input');
            let matches=[];
            function draw() {
                matches=pool.filter(p=>p.name.toLowerCase().includes(query.value.trim().toLowerCase()) &&
                    (!batch?.value || batch.value===p.batch) && (!owner?.value || owner.value===p.mentor));
                area.querySelector('small').textContent=pool.filter(p=>selected.has(p.id)).length+' selected';
                area.querySelector('.aud-options').innerHTML=matches.map(p=>`<label class="aud-check"><input type="checkbox" value="${p.id}" ${selected.has(p.id)?'checked':''}>${p.name}${intern?' · '+p.batch+' · '+person(p.mentor).name:''}</label>`).join('') || '<p>No matches</p>';
            }
            query.oninput=draw;
            area.onchange=e=>{
                if(e.target.type==='checkbox') {
                    if(e.target.checked) selected.add(e.target.value);else selected.delete(e.target.value);
                    area.querySelector('small').textContent=pool.filter(p=>selected.has(p.id)).length+' selected';
                } else draw();
                refresh();
            };
            const [all,clear]=area.querySelectorAll('button');
            all.onclick=()=>{matches.forEach(p=>selected.add(p.id));draw();refresh();};
            clear.onclick=()=>{pool.forEach(p=>selected.delete(p.id));draw();refresh();};
            draw();
            node.querySelector('[data-lists]').append(area);
        }
        function rebuild() {
            node.querySelector('[data-lists]').replaceChildren();
            if(['staff','custom'].includes(scopeInput.value)) list('Mentor');
            if(['students','custom','assigned'].includes(scopeInput.value)) list('Intern');
            refresh();
        }
        scopeInput.onchange=rebuild;
        node.querySelectorAll('[data-ref]').forEach(box=>box.onchange=()=>{
            if(box.checked) links.add(+box.dataset.ref);else links.delete(+box.dataset.ref);
            refresh();
        });
        status.addEventListener('change',refresh);
        rebuild();
        return {value,valid:()=>{
            if(refresh()) return true;
            node.querySelector('[role=alert]').scrollIntoView({block:'center'});
            return false;
        }};
    }
    window.Audience={me,admin,mentor,people,resources,labels,statuses,batches,choices,author,manage,recipients,
        receives,visible,tabs,inTab,read,write,toast,ask,notify,date,tag,picker,esc};
})();
