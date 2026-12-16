(() => {
    const storageKey = 'portal.wall.demo.v1';
    const categories = ['General Discussion', 'Suggestions', 'Concerns', 'Appreciation', 'Learning Reflections', 'Activity Requests', 'Technical Questions'];
    const feedback = category => ['Suggestions', 'Concerns', 'Activity Requests'].includes(category);
    const statuses = ['Unaddressed', 'Under Review', 'Addressed'];
    const initialStatus = category => feedback(category) ? statuses[0] : '';
    const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
    const format = new Intl.DateTimeFormat('en-PH', {month:'short', day:'numeric', hour:'numeric', minute:'2-digit'});
    const time = date => format.format(date);
    const ago = hours => Date.now() - hours * 3600000;
    const author = post => post.anonymous ? 'Anonymous Intern' : post.name;
    const count = post => post.comments.length;
    const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

    function examples() {
        function post(id, hours, name, role, category, title, message, extras = {}) {
            return {id, date:ago(hours), name, role, category, title, message, comments:[], status:initialStatus(category), ...extras};
        }
        return {history:[], posts:[
            post(1, 28, 'Mia Santos', 'Mentor', categories[0], 'What should we cover in Friday’s SRE clinic?',
                'Bring a question from your sandbox work. We’ll start with dashboard queries and leave time for a live walkthrough.', {pinned:true,
                    comments:[{name:'Paolo Reyes', role:'Intern', date:ago(20), message:'Could we look at how to choose an alert threshold?'}]}),
            post(2, 1, '', 'Intern', categories[2], 'Can we get more time for the monitoring lab?',
                'The lab overlaps with our team check-in on Wednesday. Could we move the deadline to Thursday afternoon?', {anonymous:true}),
            post(3, 3, 'Bea Cruz', 'Intern', categories[6], 'Why does my latency chart have gaps?',
                'I see gaps on the five-minute view in Grafana, but the one-hour chart looks fine. Which setting should I check first?'),
            post(4, 6, 'Paolo Reyes', 'Intern', categories[5], 'Request for a mock incident drill',
                'Could we practice incident handoffs in pairs before the next rotation?', {status:'Under Review', comments:[
                    {name:'Mia Santos',role:'Mentor',date:ago(5),message:'I’m checking availability for a short drill on Friday.'}]}),
            post(5, 9, 'Luis Tan', 'Intern', categories[0], 'Join my weekend sale',
                'I’m selling accessories this weekend. Message me for a price list.', {report:'Unrelated advertising'}),
            post(6, 24, '', 'Intern', categories[1], 'Keep the onboarding checklist in Resources',
                'One shared checklist would help incoming interns find the setup guides.', {anonymous:true,status:'Addressed',comments:[
                    {name:'Ana Lim',role:'Admin',date:ago(14),message:'The checklist is now in Resources under Guides.'}]}),
            post(7, 45, 'Bea Cruz', 'Intern', categories[3], 'Thank you for the code review',
                'The notes on my first pull request helped me simplify the health check. Thank you, mentors!'),
            post(8, 50, 'Luis Tan', 'Intern', categories[4], 'My first week with service dashboards',
                'Comparing error rate with request volume made it easier to explain what changed during a traffic spike.')
        ]};
    }

    let state;
    try { state = JSON.parse(sessionStorage.getItem(storageKey)); } catch { /* Storage may be disabled. */ }
    state ??= examples();
    function save() {
        try { sessionStorage.setItem(storageKey, JSON.stringify(state)); } catch { /* Keep the current page usable. */ }
    }
    save();
    const byDate = (a,b) => b.date - a.date;
    window.addEventListener('pageshow',event => { if (event.persisted) location.reload(); });
    const preview = document.querySelector('#wall-preview');
    if (preview) {
        const posts = state.posts.slice().sort(byDate);
        preview.innerHTML = '<small>' + plural(posts.length, 'discussion') + ' · ' + posts.filter(p => p.status === 'Addressed').length + ' addressed</small>' +
            (posts.slice(0,2).map(p => `<a href="?view=freedom-wall#post-${p.id}"><strong>${escape(p.title)}</strong><small>${escape(author(p))} · ${plural(count(p),'comment')}</small></a>`).join('') || '<p>No discussions yet.</p>');
        return;
    }

    const wall = document.querySelector('#wall');
    if (!wall) return;
    const {role, user, name} = wall.dataset;
    const admin = role === 'Admin';
    const intern = role === 'Intern';
    const tabs = admin ? ['All Posts','Reported Posts','Moderation History'] : intern ? ['All Posts','My Posts','Pinned Posts'] :
        ['Recent Discussions','Feedback Needing Attention','Activity Requests','Addressed Feedback'];
    const $ = id => wall.querySelector('#wall-' + id);
    const form = $('form');
    const dialog = $('dialog');
    const options = list => list.map(item => `<option>${item}</option>`).join('');
    $('category').innerHTML = '<option value="">All categories</option>' + options(categories);
    $('status').innerHTML = '<option value="">All statuses</option>' + options(statuses);
    let tab = tabs[0];
    let toastTimer;
    const expanded = new Set();
    const needsAttention = p => p.status && p.status !== 'Addressed';
    function inTab(p, view) {
        switch (view) {
            case 'Reported Posts': return !!p.report;
            case 'My Posts': return p.owner === user;
            case 'Pinned Posts': return p.pinned;
            case 'Feedback Needing Attention': return needsAttention(p);
            case 'Activity Requests': return p.category === view;
            case 'Addressed Feedback': return p.status === 'Addressed';
            default: return true;
        }
    }

    function render() {
        const posts = state.posts;
        if (admin) {
            const stats = {'Total Posts':posts.length, 'Unaddressed Feedback':posts.filter(needsAttention).length,
                'Addressed Feedback':posts.filter(p => p.status === 'Addressed').length, 'Reported Posts':posts.filter(p => p.report).length};
            $('stats').innerHTML = Object.entries(stats).map(([label,n]) => `<div>${label}<strong>${n}</strong></div>`).join('');
        }
        $('tabs').innerHTML = tabs.map(view => `<button data-action="tab" data-view="${view}" aria-pressed="${tab === view}">${view}
            <span>${view === 'Moderation History' ? state.history.length : posts.filter(p => inTab(p,view)).length}</span></button>`).join('');
        renderFeed();
    }

    function renderFeed() {
        const history = tab === 'Moderation History';
        wall.querySelector('.wall-tools').hidden = history;
        if (history) {
            $('feed').innerHTML = state.history.map(h => `<div class="wall-entry"><strong>${escape(h.action)} · ${escape(h.title)}</strong><small>${escape(h.name)} · ${time(h.date)}</small></div>`).join('') ||
                '<p class="wall-empty">Moderation actions will appear here.</p>';
            return;
        }
        const q = $('query').value.trim().toLowerCase();
        const category = $('category').value;
        const status = $('status').value;
        const activeFilters = [category,status,$('sort').selectedIndex].filter(Boolean).length;
        $('toggle').textContent = activeFilters ? 'Filters (' + activeFilters + ')' : 'Filters';
        const sorted = state.posts.filter(p => inTab(p,tab) && (!category || p.category === category) && (!status || p.status === status) &&
            [author(p),p.title,p.message,p.category,...p.comments.map(c => c.message)].some(text => text.toLowerCase().includes(q)))
            .sort([byDate,(a,b) => a.date-b.date,(a,b) => count(b)-count(a) || byDate(a,b)][$('sort').selectedIndex]);
        const pinned = sorted.filter(p => p.pinned);
        const regular = sorted.filter(p => !p.pinned);
        $('feed').innerHTML = (pinned.length ? '<h2 class="wall-section">Pinned posts</h2>' + pinned.map(article).join('') : '') +
            (pinned.length && regular.length ? '<h2 class="wall-section">Discussions</h2>' : '') + regular.map(article).join('') ||
            `<div class="wall-empty">${q || category || status ? 'No matching discussions. ' + button('reset','Clear filters') :
                tab === 'Reported Posts' ? 'No reports awaiting review.' : tab === 'My Posts' ? 'Your posts will appear here.' : 'No posts in this view yet.'}</div>`;
    }

    function button(action,label) {
        return `<button type="button" data-action="${action}">${label}</button>`;
    }
    function identity(person) {
        return `<strong>${escape(author(person))}</strong><span class="wall-role" data-role="${person.role}">${person.role}</span><time>${time(person.date)}</time>`;
    }
    function article(p) {
        const own = p.owner === user;
        const open = expanded.has(p.id);
        const menu = admin ? button('pin',p.pinned ? 'Unpin post' : 'Pin post') + button('hide','Hide post') + button('remove','Remove post') :
            own ? button('edit','Edit post') + button('delete','Delete post') : button('report','Report post');
        const status = p.status ? `<span class="wall-status" data-status="${p.status}">${p.status}</span>` : '';
        return `<article class="wall-post" id="post-${p.id}" data-id="${p.id}">
            <header>
                <span class="wall-avatar" aria-hidden="true">${p.anonymous ? '?' : escape(p.name.split(/\s+/).slice(0,2).map(s => s[0]).join(''))}</span>
                <div><div class="wall-meta">${identity(p)}</div><small>Batch 2026</small></div>
                <details><summary aria-label="More options for ${escape(p.title)}">•••</summary><div>${menu}</div></details>
            </header>
            <div class="wall-tags"><span>${p.category}</span>${status}${admin && p.report ? '<span class="wall-flag">Reported</span>' : ''}</div>
            <h3>${escape(p.title)}</h3><p>${escape(p.message)}</p>
            <footer>
                <button data-action="comments" aria-expanded="${open}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16v13H9l-5 4zM8 9h8m-8 4h5"/></svg>${plural(count(p),'comment')}</button>
                ${button('comment',intern ? 'Comment' : 'Reply')}
                ${!intern && p.status && p.status !== 'Addressed' ? ((!admin && p.status !== 'Under Review' ? button('reviewing','Mark under review') : '') + button('address','Mark addressed')) : ''}
                ${admin && p.report ? button('review','Review report') : ''}
            </footer>
            ${open ? '<div class="wall-thread">' + (p.comments.map((c,i) => `<div class="wall-comment ${c.parent != null ? 'wall-reply' : ''}">
                <div class="wall-meta">${identity(c)}</div><p>${c.parent != null ? '<strong>↳ ' + escape(author(p.comments[c.parent])) + ' </strong>' : ''}${escape(c.message)}</p>
                <button data-action="reply" data-index="${i}">Reply</button></div>`).join('') || '<small>Be the first to comment.</small>') + '</div>' : ''}
        </article>`;
    }

    function resetFilters() {
        $('query').value = $('category').value = $('status').value = '';
        $('sort').selectedIndex = 0;
    }
    function notify(message) {
        clearTimeout(toastTimer);
        $('toast').textContent = message;
        toastTimer = setTimeout(() => $('toast').textContent = '', 3200);
    }
    function promptUser(title,fields,submit,commit) {
        form.innerHTML = `<h2 id="wall-dialog-title">${title}</h2>${fields}
            <footer><button type="button" class="button button-quiet" data-action="cancel">Cancel</button>
            <button class="button" type="submit">${submit}</button></footer>`;
        form.onsubmit = event => {
            event.preventDefault();
            for (const field of form.querySelectorAll('[required]')) {
                if (!field.value.trim()) {
                    field.setCustomValidity('Please enter some text.');
                    field.oninput = () => field.setCustomValidity('');
                    field.reportValidity();
                    return;
                }
            }
            dialog.close();
            commit(new FormData(form));
            save();
            render();
        };
        dialog.showModal();
    }

    function compose(post) {
        promptUser(post ? 'Edit post' : 'Create Post', `
            <label>Post category<select name="category">${options(categories)}</select></label>
            <label>Title<input name="title" required maxlength="120" value="${escape(post?.title || '')}"></label>
            <label>Message<textarea name="message" rows="5" required maxlength="3000">${escape(post?.message || '')}</textarea></label>
            ${intern ? '<label class="wall-check"><input type="checkbox" name="anonymous"> Post anonymously</label>' : ''}
            <small>Prototype only. Use sample information. Posts stay in this browser tab.</small>`,
            post ? 'Save changes' : 'Publish Post', data => {
                const category = data.get('category');
                const values = {title:data.get('title').trim(), message:data.get('message').trim(), category,
                    anonymous:data.has('anonymous'), status:post?.category === category ? post.status : initialStatus(category)};
                if (post) Object.assign(post,values);
                else {
                    const date = Date.now();
                    state.posts.unshift({...values, date, id:date, owner:user, name, role, comments:[]});
                }
                resetFilters();
                tab = tabs[0];
                notify(post ? 'Post updated.' : 'Post published.');
            });
        if (post) {
            form.elements.category.value = post.category;
            form.elements.anonymous.checked = post.anonymous;
        }
    }

    function discuss(post,index) {
        const parent = index == null ? null : Number(index);
        const title = parent == null ? 'Add a comment' : 'Reply to ' + escape(author(post.comments[parent]));
        const anonymous = post.anonymous && post.owner === user;
        promptUser(title, `<strong>${escape(post.title)}</strong>
            <label>Message<textarea name="message" rows="4" maxlength="1600" required autofocus></textarea></label>
            <small>Posting as ${anonymous ? 'Anonymous Intern' : escape(name)}</small>`,parent == null ? 'Post comment' : 'Send reply',data => {
            post.comments.push({parent,role,name,anonymous,date:Date.now(),message:data.get('message').trim()});
            expanded.add(post.id);
            notify(parent == null ? 'Comment posted.' : 'Reply posted.');
            requestAnimationFrame(() => document.querySelector('#post-' + post.id + ' .wall-comment:last-child')?.scrollIntoView({block:'nearest'}));
        });
    }

    function moderate(action,p) {
        const actions = {
            pin:[p.pinned ? 'Unpin post' : 'Pin post',p.pinned ? 'Post unpinned' : 'Post pinned'],
            hide:['Hide post','Post hidden'], remove:['Remove post','Post removed'], delete:['Delete post','Post deleted'],
            address:['Mark addressed','Feedback addressed'], reviewing:['Mark under review','Feedback under review'],
            review:['Review report','Report dismissed'], report:['Report post','Report submitted']
        };
        const [label,result] = actions[action];
        let fields = `<p>${escape(p.title)}</p>`;
        if (action === 'report') fields += '<label>Reason<textarea name="reason" required maxlength="500" rows="3"></textarea></label>';
        if (action === 'review') fields += `<p>Reported for <strong>${escape(p.report)}</strong></p>
            <label>Decision<select name="decision"><option value="dismiss">Dismiss report and keep post</option><option value="hide">Hide post</option><option value="remove">Remove post</option></select></label>`;
        promptUser(label,fields,action === 'review' ? 'Confirm decision' : label,data => {
            const decision = data.get('decision') || action;
            if (decision === 'report') p.report = [p.report,data.get('reason').trim()].filter(Boolean).join(' · ');
            if (decision === 'dismiss') delete p.report;
            if (decision === 'pin') p.pinned = !p.pinned;
            if (decision === 'address') p.status = 'Addressed';
            if (decision === 'reviewing') p.status = 'Under Review';
            if (['delete','remove','hide'].includes(decision)) state.posts = state.posts.filter(item => item !== p);
            const outcome = actions[decision]?.[1] || result;
            if (admin) state.history.unshift({action:outcome,title:p.title,date:Date.now(),name});
            notify(outcome + '.');
        });
    }

    $('query').addEventListener('input',renderFeed);
    for (const select of wall.querySelectorAll('.wall-tools select')) select.addEventListener('change',renderFeed);
    document.addEventListener('click',event => {
        for (const menu of wall.querySelectorAll('details[open]')) {
            if (!menu.contains(event.target) || event.target.closest('button')) menu.open = false;
        }
    },true);
    wall.addEventListener('keydown',event => {
        if (event.key === 'Escape') wall.querySelectorAll('details[open]').forEach(menu => menu.open = false);
    });
    wall.addEventListener('click',event => {
        const control = event.target.closest('[data-action]');
        if (!control) return;
        const {action,view,index} = control.dataset;
        const post = state.posts.find(p => p.id === Number(control.closest('article')?.dataset.id));
        switch (action) {
            case 'filters':
                control.setAttribute('aria-expanded', control.getAttribute('aria-expanded') !== 'true');
                break;
            case 'cancel': dialog.close(); break;
            case 'tab': tab = view; resetFilters(); render(); $('tabs').querySelector('[aria-pressed=true]').focus(); break;
            case 'reset': resetFilters(); renderFeed(); break;
            case 'create': compose(); break;
            case 'edit': compose(post); break;
            case 'comments':
                if (expanded.has(post.id)) expanded.delete(post.id);
                else expanded.add(post.id);
                renderFeed();
                document.querySelector('#post-' + post.id + ' [data-action=comments]').focus({preventScroll:true});
                break;
            case 'comment': case 'reply': discuss(post,index); break;
            default: moderate(action,post);
        }
    });
    render();
    if (/^#post-\d+$/.test(location.hash)) document.querySelector(location.hash)?.scrollIntoView();
})();
