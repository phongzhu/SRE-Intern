(() => {
    const root=document.querySelector('#reports');
    const {route,home}=root.dataset;
    const types={daily:'Daily Report',weekly:'Weekly Activity Report',technical:'Technical Report'};
    const statuses=['Draft','Submitted','Under Review','Needs Revision','Approved'];
    const exports=['Daily Reports','Consolidated Daily Reports','Weekly Activity Reports','Technical Reports','Internship Accomplishment Summary','Report Submission Summary'];
    const exportKeys=['daily','consolidated','weekly','technical','accomplishments','submissions'];
    const exportLimit=200;
    const $=id=>document.getElementById('rp-'+id);
    const main=$('content'), dialog=$('dialog');
    // Dates are plain YYYY-MM-DD strings, so arithmetic stays in UTC.
    function day(offset,base) {
        const date=new Date(base);
        date.setUTCDate(date.getUTCDate()+offset);
        return date.toISOString().slice(0,10);
    }
    const monday=date=>day(-((new Date(date).getUTCDay()+6)%7),date);

    // Read the cookie each time: signing in again from another tab replaces the token.
    const csrf=()=>document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || root.dataset.csrf;
    async function request(path,body) {
        let response;
        try {
            response=await fetch(home+path,body?{method:'POST',body,headers:{'X-CSRFToken':csrf()}}:{});
        } catch { throw new Error('The portal could not be reached. Check your connection and try again.'); }
        if(response.redirected) throw new Error('Your session has ended. Sign in from another tab, then try again.');
        if(response.status===413) throw new Error('Choose files totaling 9 MB or less.');
        if(response.status===404) throw new Error('This report is unavailable. It may belong to someone else or still be a draft.');
        const result=await response.json().catch(()=>null);
        if(!response.ok || !result) {
            throw Object.assign(new Error(result?.error || 'Something went wrong. Reload the page and try again.'),{field:result?.field});
        }
        return result;
    }

    let state,intern,admin,name,today,week,categories,tasks,people;
    async function load() {
        state=await request('data/');
        intern=state.role==='Intern';
        admin=state.role==='Admin';
        ({today,categories,tasks,people}=state);
        week=monday(today);
        name=people.find(p=>p.id===state.me)?.name;
    }
    const person=r=>people.find(p=>p.id===r.owner) || {name:r.name || 'Former intern'};
    const visible=()=>state.rows;
    function keep(report) {
        state.rows=[report,...state.rows.filter(r=>r.id!==report.id)];
        return report;
    }
    const latest=(a,b)=>b.stamp.localeCompare(a.stamp);
    const title=r=>r.type==='technical'?r.title || 'Untitled report':r.type==='weekly'?'Weekly Activity Report · WAR #'+(r.number||'—'):'Daily Report · Day '+(r.number||'—');
    const esc=value=>String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
    const fmt=date=>date?new Date(date+'T00:00:00').toLocaleDateString('en-PH',{month:'short',day:'numeric',year:'numeric'}):'—';
    const period=r=>fmt(r.start)+(r.end && r.end!==r.start?' – '+fmt(r.end):'');
    const badge=status=>`<span class="report-status" data-status="${status}">${status}</span>`;
    const link=(path,label,style='')=>`<a class="${style}" href="#${path}">${esc(label)}</a>`;
    const btn=(action,label,style='',disabled=false)=>`<button type="button" class="${style}" data-rp="${action}" ${disabled?'disabled':''}>${label}</button>`;
    const card=(heading,body)=>`<section class="panel reporting-table-card"><header class="report-section-heading"><h2>${esc(heading)}</h2></header>${body}</section>`;
    const empty=text=>`<p class="rp-empty">${text}</p>`;
    const input=(id,label,value='',type='text',attrs='')=>`<label>${label}<input name="${id}" type="${type}" value="${esc(value)}" ${attrs}></label>`;
    const select=(id,label,values,current='',placeholder='')=>`<label>${label}<select name="${id}">${placeholder?`<option value="">${placeholder}</option>`:''}
        ${values.map(v=>`<option ${current===v?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`;
    const area=(id,label,value='',required=true)=>`<label class="rp-wide">${label}<textarea rows="3" name="${id}" maxlength="6000" ${required?'required':''}>${esc(value)}</textarea></label>`;
    let timer,tab,current,page=1,filters={},saving=false;
    const perPage=6;
    function toast(text) {
        clearTimeout(timer); $('toast').textContent=text;
        timer=setTimeout(()=>$('toast').textContent='',4200);
    }
    function confirmAction(heading,message,label,commit) {
        dialog.innerHTML=`<h2 id="rp-question">${esc(heading)}</h2><p>${esc(message)}</p>
            <div class="rp-actions">${btn('cancel','Cancel')}${btn('confirm',label,'button')}</div>`;
        dialog.querySelector('[data-rp=confirm]').onclick=()=>{dialog.close();commit();};
        dialog.showModal();
    }
    const pending=r=>r.type!=='daily' && ['Submitted','Under Review'].includes(r.status);
    const canEdit=r=>intern && (r.status==='Draft'||r.status==='Needs Revision');
    const dateInputs=(start,end)=>input('start','From',start,'date')+input('end','To',end,'date');
    const groups=values=>Array.from(new Set(values));

    const headings={overview:'Reports',daily:'Daily Reports',weekly:'Weekly Activity Reports',technical:'Technical Reports',exports:'Report Exports'};
    function browser() {
        const overview=tab==='overview', exporting=tab==='exports';
        const owner=`<label>Intern<select name="owner">${intern?'':'<option value="">All interns</option>'}
            ${people.map(p=>`<option value="${p.id}" ${filters.owner===p.id?'selected':''}>${esc(p.name)}</option>`).join('')}</select></label>`;
        const available=statuses.filter(s=>(intern||s!=='Draft') && (tab!=='daily'||['Draft','Submitted'].includes(s)));
        const controls=`<div class="rp-filters" id="rp-filters">
            ${exporting?select('format','Report type',exports,filters.format):''}
            ${overview||exporting?'':input('q','Search',filters.q,'search','placeholder="Search reports…"')}
            <button type="button" class="rp-toggle" data-rp="filters" aria-expanded="false">Filters</button>
            ${exporting||(!intern&&!overview)?owner:''}
            ${tab==='technical'?select('category','Category',categories,filters.category,'All categories'):''}
            ${overview?'':select('status','Status',available,filters.status,'All statuses')}
            ${dateInputs(filters.start,filters.end)}
            ${overview?'':select('sort','Sort by',['Recently updated','Newest period','Oldest period','Title A–Z'],filters.sort)}
            ${btn('reset','Reset')}
        </div><div id="rp-results"></div>`;
        const notice=intern&&tab==='daily'&&state.dayOff?`<div class="panel reporting-table-card"><strong>No daily report is expected today.</strong><p>Your schedule marks today as a day off.</p></div>`:'';
        main.innerHTML=notice+(overview ? dashboard(visible().sort(latest))+card('Recent submissions',controls) : controls);
        $('filters').oninput=e=>{
            filters[e.target.name]=e.target.value;
            page=1;results();
        };
        results();
    }
    function filtered() {
        const f=filters;
        const type=tab==='exports'?['daily','daily','weekly','technical'][exports.indexOf(f.format||exports[0])]:types[tab]?tab:null;
        const rows=visible().filter(r=>
            (!type||r.type===type) && (!f.owner||r.owner===f.owner) &&
            (!f.category||r.category===f.category) && (!f.status||r.status===f.status) &&
            (!f.start||r.end>=f.start) && (!f.end||r.start<=f.end) &&
            (!f.q||[person(r).name,title(r),r.category,r.activities,r.experience,r.pending,r.problems,r.artifacts,r.objective,r.description,r.task,r.start].join(' ').toLowerCase().includes(f.q.trim().toLowerCase()))
        );
        return rows.sort({'Newest period':(a,b)=>b.start.localeCompare(a.start),'Oldest period':(a,b)=>a.start.localeCompare(b.start),
            'Title A–Z':(a,b)=>title(a).localeCompare(title(b))}[f.sort]||latest);
    }
    function table(rows,paginate=true) {
        if(!rows.length) return empty('No reports match this selection. Try another reporting period or reset the filters.');
        const pages=Math.ceil(rows.length/perPage);
        page=Math.min(page,pages);
        const slice=paginate?rows.slice((page-1)*perPage,page*perPage):rows;
        return `<div class="reporting-table-scroll"><table class="reporting-table"><thead><tr><th>Report</th>${intern?'':'<th>Intern</th>'}<th>Reporting period</th><th>Status</th><th>Updated</th><th>Actions</th></tr></thead>
            <tbody>${slice.map(r=>`<tr><td><strong>${esc(title(r))}</strong><small>${esc(r.category||r.shift||'eTap Inc.')}</small></td>
                ${intern?'':`<td>${esc(person(r).name)}</td>`}
                <td>${period(r)}</td><td>${badge(r.status)}</td><td>${fmt(r.updated)}</td>
                <td><div class="rp-actions">${link('view/'+r.id,!intern&&pending(r)?'Review':'View','rp-link')}
                ${canEdit(r)?link('edit/'+r.id,r.status==='Draft'?'Edit':'Revise','rp-link'):''}</div></td></tr>`).join('')}</tbody></table></div>
            ${paginate&&pages>1?`<nav class="report-pagination" aria-label="Report pages">${btn('previous','Previous','',page===1)}Page ${page} of ${pages}${btn('next','Next','',page===pages)}</nav>`:''}`;
    }
    function results() {
        const out=$('results');
        const activeCount=Object.entries(filters).filter(([k,v])=>v && !['q','format'].includes(k)).length;
        root.querySelector('.rp-toggle').textContent=activeCount?'Filters ('+activeCount+')':'Filters';
        if(filters.start&&filters.end&&filters.start>filters.end) { out.innerHTML=empty('Choose an end date on or after the start date.');return; }
        const rows=filtered();
        if(tab==='overview') {
            out.innerHTML=table(rows.filter(r=>r.status!=='Draft').slice(0,5),false);
            return;
        }
        const exporting=tab==='exports';
        out.innerHTML=`<section class="panel reporting-table-card"><header class="report-section-heading">
            <div><h2>${rows.length} report${rows.length===1?'':'s'}</h2>${exporting?'<p>Preview or download the entire selection.</p>':''}</div>
            ${exporting?`<div class="rp-actions">${btn('export','Preview export','button',!rows.length)}${downloads(!rows.length)}</div>`:''}</header>
            ${table(rows)}</section><div id="rp-export"></div>`;
    }
    function dashboard(rows) {
        const sent=rows.filter(r=>r.status!=='Draft');
        const count=s=>rows.filter(r=>r.status===s).length;
        const metrics=intern?{'My submitted reports':sent.length,'Draft reports':count('Draft'),'Needs revision':count('Needs Revision'),'Approved reports':count('Approved')}:
            admin?{'Daily reports submitted':sent.filter(r=>r.type==='daily').length,'Weekly reports submitted':sent.filter(r=>r.type==='weekly').length,
                'Technical reports submitted':sent.filter(r=>r.type==='technical').length,'Pending review':sent.filter(pending).length}:
            {'Assigned interns':people.length,'Submitted reports':sent.length,'Pending review':sent.filter(pending).length,'Needs revision':count('Needs Revision')};
        let panels;
        if(intern) {
            const feedback=state.feedback.map(h=>({...h,r:rows.find(r=>r.id===h.report)})).filter(h=>h.r).slice(0,3);
            const deadlines=[...(state.dayOff?[]:[['daily',today]]),['weekly',day(4,week)<today?day(11,week):day(4,week)]]
                .filter(([type,date])=>!visible().some(r=>r.status!=='Draft'&&r.type===type&&(type==='daily'?r.start===date:monday(r.start)===monday(date))));
            panels=card('Upcoming deadlines',deadlines.map(([type,date])=>`<div class="rp-line">${link(type,types[type])}<small>${fmt(date)} · 5 PM</small></div>`).join('')||empty('You’re up to date.'))+
                card('Recent mentor feedback',feedback.map(h=>`<div class="rp-note">${link('view/'+h.r.id,title(h.r))}<small>${esc(h.by)} · ${fmt(h.date)}</small><p>${esc(h.feedback)}</p></div>`).join('')||empty('No feedback in this period.'));
        } else {
            const target=week;
            const cohort=people.filter(p=>p.active);
            const missing=cohort.filter(p=>!sent.some(r=>r.owner===p.id&&r.type==='weekly'&&monday(r.start)===target));
            const submitted=cohort.length-missing.length;
            const summary=`<div class="rp-line"><span>Week of ${fmt(target)}</span><strong>${submitted} / ${cohort.length} submitted</strong></div>
                <progress max="${cohort.length||1}" value="${submitted}" aria-label="Weekly submissions"></progress>
                <h3>Interns awaiting submission</h3><ul class="missing-intern-list">${missing.map(p=>`<li>${esc(p.name)}</li>`).join('')||'All weekly reports submitted.'}</ul>`;
            const totals=new Map();
            for(const r of sent) {
                const key=r.category||types[r.type];
                totals.set(key,(totals.get(key)||0)+1);
            }
            panels=card('Weekly submission progress',summary)+card('Submissions by category',
                [...totals].sort((a,b)=>b[1]-a[1]).map(([label,n])=>`<div class="rp-bar"><span>${esc(label)}</span><progress aria-label="${esc(label)}" value="${n}" max="${sent.length}"></progress><strong>${n}</strong></div>`).join('')||empty('No submissions in this period.'));
        }
        return `<div class="reporting-metrics">${Object.entries(metrics).map(([label,n])=>`<article class="report-metric"><span>${label}</span><strong>${n}</strong></article>`).join('')}</div>
            <div class="reporting-overview-grid">${panels}</div>`;
    }

    function editor(row) {
        current=row;
        const r=row, daily=r.type==='daily', weekly=r.type==='weekly';
        const revision=r.status==='Needs Revision';
        const accepted=state.accept[r.upload?'upload':'attachment'];
        const heading=(r.id?(revision?'Revise ':'Edit '):r.upload?'Upload existing report · ':'Create ')+types[r.type];
        const task=select('task','Related task (optional)',groups([...(r.task?[r.task]:[]),...tasks]),r.task,'No linked task');
        const dates=input('start',daily?'Activity date':'Start date',r.start,'date','required')+
            (daily?'':input('end','End date',r.end,'date','required'));
        const problems=area('problems',daily||weekly?'Problems encountered (optional)':'Problems encountered',r.problems,false);
        let fields;
        if(daily) fields=dates+input('number','Internship day number',r.number,'number','min="1" required')+
            select('shift','Assigned shift',state.shifts,r.shift)+
            input('hours','Reported working hours',r.hours,'number','required min="0" max="24" step=".25"')+task+
            `<div class="rp-line rp-wide"><small>Start from the progress you recorded on your tasks for this date.</small>${btn('import-tasks','Import task updates')}</div>`+
            area('activities','Activities performed',r.activities)+problems;
        else if(weekly) fields=input('number','WAR number',r.number,'number','required min="1"')+
            input('author','Name of intern',name,'text','readonly')+dates+
            area('experience','Experience',r.experience)+
            `<div class="rp-line rp-wide"><small>Import daily activities, then keep only finished tasks.</small>${btn('import','Import Daily Reports')}</div>`+
            area('activities','Tasks finished',r.activities)+
            area('pending','Pending tasks',r.pending,false)+
            area('problems','Challenges encountered',r.problems,false)+
            area('artifacts','Artifacts',r.artifacts,false);
        else fields=input('title','Report title',r.title,'text','required maxlength="160"')+select('category','Report category',categories,r.category)+
            dates+task+(r.upload?area('description','Short description',r.description):area('objective','Objective',r.objective)+area('method','Procedure or methodology',r.method)+
            problems+area('results','Results and findings',r.results)+area('conclusion','Conclusion and recommendations',r.conclusion));
        main.innerHTML=`<div>${link(tab,'← Back to reports')}</div><form id="rp-editor" class="panel reporting-table-card" novalidate>
            <header class="report-section-heading"><div><h1>${heading}</h1><p>${daily?'Include all shift activities in one entry. No approval is required.':weekly?'One WAR per reporting week, Monday through Sunday.':'Your mentor and the administrators review this report.'}</p></div></header>
            <div class="report-form-grid">${weekly?'':input('author','Intern name',name,'text','readonly')}${fields}
                <div class="rp-wide"><label>${weekly?'Artifact files (optional)':r.upload?'Report file · PDF, Word, Excel or PowerPoint':'Supporting attachments (optional)'}
                <input name="attachment" type="file" accept="${accepted.map(ext=>'.'+ext).join(',')}" ${r.upload?'':'multiple'}></label>
                <small>${r.upload?'One file, up to 9 MB.':'Up to 10 files, 9 MB in total.'}</small>
                <div id="rp-files"></div></div>
            </div>
            <footer class="rp-actions">${link(tab,'Cancel')}${btn('draft','Save Draft')}${btn('preview','Preview Report')}
            <button class="button" type="submit">${revision?'Revise and Resubmit':daily?'Submit Daily Report':'Submit for Review'}</button></footer>
            </form><div id="rp-preview" hidden></div>`;
        const form=$('editor');
        const el=form.elements;
        if(weekly) {
            if(revision) {
                el.start.min=el.end.min=monday(r.start);
                el.start.max=el.end.max=day(6,monday(r.start));
            }
        }
        function files() {
            $('files').innerHTML=r.files.map((file,i)=>`<div class="rp-line"><span>${esc(file.name)}</span>${btn('remove-'+i,'Remove')}</div>`).join('');
        }
        files();
        el.attachment.onchange=()=>{
            const chosen=Array.from(el.attachment.files);
            el.attachment.value='';
            if(!chosen.length) return;
            if(chosen.some(f=>!accepted.includes(f.name.split('.').pop().toLowerCase()))) {toast('This file type is not accepted. Use '+accepted.join(', ')+'.');return;}
            const next=r.upload?chosen:[...r.files,...chosen];
            if(next.filter(f=>f instanceof File).reduce((n,f)=>n+f.size,0)>9*1024*1024) {toast('Choose files totaling 9 MB or less.');return;}
            if(next.length>10) {toast('Attach up to 10 files.');return;}
            r.files=next;
            files();
        };
        form.oninput=e=>e.target.setCustomValidity('');
        form.onsubmit=e=>{e.preventDefault();saveReport(false);};
        form.onclick=e=>{
            const action=e.target.dataset.rp;
            if(action?.startsWith('remove-')) {r.files.splice(Number(action.slice(7)),1);files();}
        };
    }
    function readForm() {
        const data=new FormData($('editor'));
        data.delete('attachment');data.delete('author');
        const r={...current,...Object.fromEntries(Array.from(data,([k,v])=>[k,v.trim()]))};
        if(r.type==='daily') r.end=r.start;
        return r;
    }
    function importDaily() {
        const {start,end} = readForm();
        if(!start || !end || end<start || monday(start)!==monday(end)) {toast('Choose dates within one reporting week.');return;}
        const entries=visible().filter(r=>r.type==='daily' && r.status==='Submitted' && r.start>=start && r.start<=end).sort((a,b)=>a.start.localeCompare(b.start));
        if(!entries.length) {toast('No submitted daily reports in these dates.');return;}
        fillActivities(entries.map(r=>r.start+' · '+r.activities).join('\n'),'Daily activities imported.');
    }
    async function importTasks() {
        const {start}=readForm();
        if(!start) {toast('Choose the activity date first.');return;}
        try {
            const {text}=await request('tasks/?date='+encodeURIComponent(start));
            if(!$('editor')) return;
            if(!text) toast('No task updates were recorded on this date.');
            else fillActivities(text,'Task updates imported.');
        } catch(error) {toast(error.message);}
    }
    function fillActivities(text,done) {
        const field=$('editor').elements.activities;
        const apply=()=>{field.value=text;field.setCustomValidity('');field.focus();toast(done+' Review before submitting.');};
        if(field.value.trim()) confirmAction('Replace activities?','Importing replaces the text you have entered.','Import',apply);
        else apply();
    }
    function saveReport(draft) {
        const form=$('editor'), r=readForm();
        const fail=message=>{form.hidden=false;$('preview').hidden=true;toast(message);};
        if(!r.start || !r.end || r.start>r.end) return fail('Choose a valid reporting period.');
        if(r.type==='weekly') {
            if(monday(r.start)!==monday(r.end)) return fail('Dates must be within one Monday–Sunday week.');
            if(r.status==='Needs Revision' && monday(current.start)!==monday(r.start)) return fail('This WAR belongs to a different reporting week.');
            const existing=visible().find(other=>other.id!==r.id && other.type==='weekly' && monday(other.start)===monday(r.start));
            if(existing) return fail('A WAR already exists for this week. Open it from Weekly Reports.');
        }
        if(!draft) {
            for(const field of form.querySelectorAll('[required]')) field.setCustomValidity(field.value.trim()?'':'Enter a value.');
            if(!form.checkValidity()) {fail('Complete the required fields.');form.reportValidity();return;}
            if(r.upload && !r.files.length) return fail('Select a report file before submitting.');
        }
        const commit=async()=>{
            if(saving) return;
            saving=true;
            const body=new FormData();
            for(const field of form.querySelectorAll('[name]:not([name=attachment],[name=author])')) body.append(field.name,field.value.trim());
            if(r.type==='daily') body.set('end',r.start);
            for(const file of r.files) {
                if(file instanceof File) body.append('attachment',file);
                else body.append('keep',file.id);
            }
            body.append('type',r.type);
            body.append('upload',Boolean(r.upload));
            body.append('intent',draft?'draft':'submit');
            if(r.id) {body.append('id',r.id);body.append('version',r.version);}
            try {
                const {report}=await request('save/',body);
                keep(report);
                filters={};page=1;
                if(form.isConnected) location.hash='view/'+report.id;
                toast(draft?'Draft saved.':r.type==='daily'?'Daily report submitted.':'Submitted for review.');
            } catch(error) {
                // Keep everything the intern typed so they can fix it or retry.
                if(form.isConnected) {fail(error.message);form.elements[error.field]?.focus?.();}
                else toast(error.message);
            } finally {saving=false;}
        };
        if(draft) commit();
        else confirmAction('Submit report?',r.type==='daily'?'Your mentor can read your report and leave feedback.':'Your mentor will receive this version for review.','Submit',commit);
    }

    const labels={number:'Week number',shift:'Assigned shift',hours:'Reported hours',category:'Category',
        task:'Related task',experience:'Internship experience',activities:'Activities',description:'Short description',
        objective:'Objective',method:'Procedure or methodology',problems:'Problems encountered',results:'Results and findings',conclusion:'Conclusion and recommendations'};
    const attachment=file=>file.id?`<a href="${home}files/${file.id}/">${esc(file.name)}</a>`:esc(file.name);
    function weeklyDocument(r) {
        const sections=[
            ['Experience',r.experience],['Tasks finished',r.activities],
            ['Pending tasks',r.pending],['Challenges encountered',r.problems],['Artifacts',r.artifacts]
        ];
        const files=r.files||[];
        return `<article class="rp-paper rp-war">
            <header><h2>Weekly Activity Report</h2>
                <dl><div><dt>WAR number</dt><dd>${esc(r.number||'—')}</dd></div>
                    <div><dt>Name of intern</dt><dd>${esc(person(r).name)}</dd></div>
                    <div><dt>Date range</dt><dd>${period(r)}</dd></div></dl>
            </header>
            ${sections.map(([label,value])=>{
                const attachments=label==='Artifacts' && files.length
                    ? `<ul>${files.map(file=>`<li>${attachment(file)}</li>`).join('')}</ul>` : '';
                return `<section><h3>${label}</h3>${value||!attachments?`<p>${esc(value||'—')}</p>`:''}${attachments}</section>`;
            }).join('')}
        </article>`;
    }
    function documentView(r) {
        if(r.type==='weekly') return weeklyDocument(r);
        const fields=Object.entries(labels).filter(([key])=>r[key]!==undefined && r[key]!=='' && key!=='number');
        return `<article class="rp-paper"><header><small>eTap Inc.</small>
            <h2>${esc(title(r))}</h2><strong>${esc(person(r).name)}</strong> · ${period(r)}</header>
            ${fields.map(([key,label])=>`<section><h3>${label}</h3><p>${esc(r[key])}</p></section>`).join('')}
            ${r.files?.length?`<section><h3>Attachments</h3><ul>${r.files.map(f=>`<li>${attachment(f)}</li>`).join('')}</ul></section>`:''}</article>`;
    }
    function preview() {
        const r=readForm();

        $('editor').hidden=true;
        $('preview').hidden=false;
        $('preview').innerHTML=`<div class="rp-line"><h1>Report preview</h1>${btn('return','Back to edit')}</div>
            ${documentView(r)}<footer class="rp-actions">${btn('draft','Save Draft')}${btn('submit',r.status==='Needs Revision'?'Revise and Resubmit':r.type==='daily'?'Submit Daily Report':'Submit for Review','button')}</footer>`;
        window.scrollTo(0,0);
    }

    function detail(r) {
        current=r;
        const daily=r.type==='daily';
        const review=!intern&&(daily||pending(r));
        const history=r.history.slice().reverse().map(h=>`<div class="rp-note"><strong>${esc(h.status)}</strong>
            <small>${esc(h.by)} · ${fmt(h.date)}</small>${h.feedback?`<p>${esc(h.feedback)}</p>`:''}
            ${h.snapshot?`<details><summary>Submitted version</summary>${documentView(h.snapshot)}</details>`:''}</div>`).join('');
        main.innerHTML=`<header class="rp-line">${link(tab,'← Back to reports')}${badge(r.status)}
            ${canEdit(r)?link('edit/'+r.id,r.status==='Draft'?'Edit draft':r.revision?'Continue revision':'Revise and Resubmit','button'):''}</header>
            <div class="rp-detail">${documentView(r)}<aside>
            ${review?card(daily?'Optional feedback':'Report review',`
                ${!daily&&r.status==='Submitted'?btn('start','Start review'):''}
                <label>Feedback<textarea rows="4" id="rp-feedback" maxlength="2000" placeholder="Leave a note for the intern"></textarea></label>
                <div class="rp-actions">${btn('feedback','Send feedback')}${daily?'':btn('revise','Request revision')+btn('approve','Approve','button')}</div>`):''}
            ${card('Feedback and history',history||empty('This draft has not been submitted.'))}</aside></div>`;
    }
    function review(action) {
        const r=current, feedback=$('feedback').value.trim();
        if(['revise','feedback'].includes(action) && !feedback) {toast('Add feedback for the intern first.');$('feedback').focus();return;}
        const label={start:'Start review',revise:'Request revision',approve:'Approve report',feedback:'Send feedback'}[action];
        confirmAction(label+'?',title(r)+' · '+person(r).name,label,async()=>{
            if(saving) return;
            saving=true;
            const body=new FormData();
            body.append('action',action);body.append('feedback',feedback);body.append('version',r.version);
            try {
                const {report}=await request('records/'+r.id+'/review/',body);
                keep(report);
                if(current===r) detail(report);
                toast('Report updated.');
            } catch(error) {toast(error.message);} finally {saving=false;}
        });
    }

    const downloads=disabled=>btn('pdf','Download PDF','',disabled)+btn('excel','Download Excel','',disabled);
    function download(kind) {
        if(filtered().length>exportLimit) {toast('Choose a shorter period or one intern. An export holds up to '+exportLimit+' reports.');return;}
        const query=new URLSearchParams({report:exportKeys[Math.max(0,exports.indexOf(filters.format))],format:kind==='pdf'?'pdf':'xlsx'});
        for(const key of ['owner','status','start','end']) if(filters[key]) query.set(key,filters[key]);
        location.assign(home+'export/?'+query);
        toast('Preparing your download…');
    }
    function exportPreview() {
        const rows=filtered();
        const format=filters.format||exports[0];
        const index=exports.indexOf(format);
        let body;
        if(index===5) {
            body=groups(rows.map(r=>r.owner)).map(owner=>{
                const group=rows.filter(r=>r.owner===owner);
                return card(person(group[0]).name,statuses.map(status=>`<div class="rp-line"><span>${status}</span><strong>${group.filter(r=>r.status===status).length}</strong></div>`).join(''));
            }).join('');
        } else if(index===1||index===4) {
            body=groups(rows.map(r=>r.owner)).map(owner=>{
                const group=rows.filter(r=>r.owner===owner);
                return card(person(group[0]).name,(index===1?`<strong>${group.reduce((n,r)=>n+Number(r.hours),0)} reported hours</strong>`:'')+
                    group.map(r=>`<section class="rp-note"><strong>${esc(title(r))}</strong><small>${period(r)} · ${r.status}</small>
                    <p>${esc(r.activities||r.experience||r.results||r.description||'No activity recorded.')}</p></section>`).join(''));
            }).join('');
        } else body=rows.map(documentView).join('');
        $('export').innerHTML=`<header class="rp-line"><h2>${format} · Preview</h2><div class="rp-actions">${downloads(false)}${btn('close','Close preview')}</div></header>${body}`;
        $('export').scrollIntoView({block:'start'});
    }

    function initialTab() {
        if(route.startsWith('observation')) return 'technical';
        const query=new URLSearchParams(location.search).get('tab');
        return ['daily','weekly','technical','exports'].includes(query)?query:'overview';
    }
    const problem=message=>{main.innerHTML=`<section class="panel reporting-table-card">${empty(esc(message))}<div class="rp-actions">${btn('retry','Try again','button')}</div></section>`;};
    async function render() {
        if(dialog.open) dialog.close();
        const hash=location.hash, [view,arg]=hash.slice(1).split('/');
        let record;
        if(['view','edit'].includes(view) && /^\d+$/.test(arg)) {
            // Always open the stored version, including its history.
            main.innerHTML=empty('Loading report…');
            $('actions').innerHTML='';
            try {record=keep((await request('records/'+arg+'/')).report);}
            catch(error) {
                if(location.hash===hash) problem(error.message);
                return;
            }
            if(location.hash!==hash) return;
        }
        const create=intern&&view==='new'&&Object.hasOwn(types,arg);
        const edit=view==='edit'&&record&&canEdit(record);
        const show=record&&!edit;
        const next=create?arg:edit||show?record.type:['daily','weekly','technical','overview','exports'].includes(view)?view:initialTab();
        if(next!==tab) {filters={};page=1;}
        tab=next;

        for(const anchor of root.querySelectorAll('.reporting-tabs a')) {
            if(anchor.hash==='#'+tab) anchor.setAttribute('aria-current','page');
            else anchor.removeAttribute('aria-current');
        }
        $('actions').innerHTML='';
        if(create) {
            const upload=location.hash==='#new/technical/upload';
            editor({owner:state.me,type:tab,status:'Draft',upload,files:[],
                start:tab==='weekly'?week:today,end:tab==='weekly'?day(4,week):today});
        } else if(edit) editor(structuredClone({...record,...record.revision}));
        else if(show) detail(record);
        else {
            if(intern&&types[tab]) $('actions').innerHTML=(tab==='technical'?link('new/technical/upload','Upload Existing Report','rp-link'):'')+
                link('new/'+tab,'+ Create '+(tab==='weekly'?'Weekly Report':types[tab]),'button');
            browser();
        }
        document.title=(main.querySelector('h1')?.textContent || headings[tab])+' | SRE Intern Portal';
        alignTab();
        window.scrollTo(0,0);
    }

    function alignTab() {
        const active=root.querySelector('.reporting-tabs [aria-current=page]');
        if(active) active.parentElement.scrollLeft=active.offsetLeft;
    }
    window.addEventListener('resize',alignTab);
    root.addEventListener('click',e=>{
        const action=e.target.closest('[data-rp]')?.dataset.rp;
        switch(action) {
            case 'filters': {
                const toggle=root.querySelector('.rp-toggle');
                toggle.setAttribute('aria-expanded',toggle.getAttribute('aria-expanded')!=='true');
                break;
            }
            case 'cancel':dialog.close();break;
            case 'reset':filters={};page=1;browser();break;
            case 'next':case 'previous':page+=action==='next'?1:-1;results();break;
            case 'draft':saveReport(true);break;
            case 'submit':saveReport(false);break;
            case 'preview':preview();break;
            case 'return':$('preview').hidden=true;$('editor').hidden=false;window.scrollTo(0,0);break;
            case 'import':importDaily();break;
            case 'start':case 'approve':case 'revise':case 'feedback':review(action);break;
            case 'export':exportPreview();break;
            case 'close':$('export').innerHTML='';$('filters').scrollIntoView();break;
case 'pdf':case 'excel':download(action);break;
            case 'import-tasks':importTasks();break;
            case 'retry':start();break;
        }
    });
    window.addEventListener('hashchange',()=>{if(state) render();});
    window.addEventListener('pageshow',e=>{if(e.persisted) location.reload();});
    async function start() {
        main.innerHTML=empty('Loading reports…');
        try {await load();} catch(error) {problem(error.message);return;}
        render();
    }
    start();
})();
