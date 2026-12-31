(() => {
    const wall = document.querySelector('#wall');
    if (!wall) return;
    const request = window.portalRequest(wall);
    const categories = ['General Discussion', 'Suggestions', 'Concerns', 'Appreciation', 'Learning Reflections', 'Activity Requests', 'Technical Questions'];
    const categoryKeys = ['general', 'suggestions', 'concerns', 'appreciation', 'reflections', 'requests', 'questions'];
    const statuses = ['Unaddressed', 'Under Review', 'Addressed'];
    const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
    const format = new Intl.DateTimeFormat('en-PH', {month:'short', day:'numeric', hour:'numeric', minute:'2-digit'});
    const time = date => format.format(new Date(date));
    const count = post => post.comments.length;
    const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

    let state = {posts:[],history:[]};
    const byDate = (a,b) => b.date.localeCompare(a.date) || b.id - a.id;
    window.addEventListener('pageshow',event => { if (event.persisted) location.reload(); });
    const {role, name} = wall.dataset;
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
            case 'My Posts': return p.own;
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
            [p.name,p.title,p.message,p.category,...p.comments.map(c => c.message)].some(text => text.toLowerCase().includes(q)))
            .sort([byDate,(a,b) => byDate(b,a),(a,b) => count(b)-count(a) || byDate(a,b)][$('sort').selectedIndex]);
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
        return `<strong>${escape(person.name)}</strong><span class="wall-role" data-role="${person.role}">${person.role}</span><time>${time(person.date)}</time>`;
    }
    function article(p) {
        const own = p.own;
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
            ${open ? '<div class="wall-thread">' + (p.comments.map(c => `<div class="wall-comment ${c.parent != null ? 'wall-reply' : ''}">
                <div class="wall-meta">${identity(c)}</div><p>${c.parent != null ? '<strong>↳ ' + escape(p.comments.find(other => other.id === c.parent)?.name || '') + ' </strong>' : ''}${escape(c.message)}</p>
                <button data-action="reply" data-comment="${c.id}">Reply</button></div>`).join('') || '<small>Be the first to comment.</small>') + '</div>' : ''}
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
    function showProblem(message) {
        const alert = form.querySelector('[role=alert]');
        alert.textContent = message;
        alert.hidden = false;
    }
    // `commit` turns the form into [path, body, what to do once it is saved].
    function promptUser(title,fields,submit,commit) {
        form.innerHTML = `<h2 id="wall-dialog-title">${title}</h2>${fields}
            <p role="alert" hidden></p>
            <footer><button type="button" class="button button-quiet" data-action="cancel">Cancel</button>
            <button class="button" type="submit">${submit}</button></footer>`;
        form.onsubmit = async event => {
            event.preventDefault();
            const send = form.querySelector('[type=submit]');
            if (send.disabled) return;
            for (const field of form.querySelectorAll('[required]')) {
                if (!field.value.trim()) {
                    field.setCustomValidity('Please enter some text.');
                    field.oninput = () => field.setCustomValidity('');
                    field.reportValidity();
                    return;
                }
            }
            const [path,body,done] = commit(new FormData(form));
            send.disabled = true;
            try {
                state = await request(path,body);
            } catch (problem) {
                showProblem(problem.message);
                return;
            } finally { send.disabled = false; }
            dialog.close();
            done();
            render();
        };
        dialog.showModal();
    }

    function compose(post) {
        const anonymous = intern || post?.anonymous;
        promptUser(post ? 'Edit post' : 'Create Post', `
            <label>Post category<select name="category">${options(categories)}</select></label>
            <label>Title<input name="title" required maxlength="120" value="${escape(post?.title || '')}"></label>
            <label>Message<textarea name="message" rows="5" required maxlength="3000">${escape(post?.message || '')}</textarea></label>
            ${anonymous ? '<label class="wall-check"><input type="checkbox" name="anonymous"> Post anonymously</label>' : ''}
            <small>Everyone in the portal can read this post.${anonymous ? ' Anonymous posts never show your name, not even to admins.' : ''}</small>`,
            post ? 'Save changes' : 'Publish Post', data => {
                data.set('category',categoryKeys[categories.indexOf(data.get('category'))]);
                return [post ? `posts/${post.id}/` : 'posts/',data,() => {
                    resetFilters();
                    tab = tabs[0];
                    notify(post ? 'Post updated.' : 'Post published.');
                }];
            });
        if (post) {
            form.elements.category.value = post.category;
            if (anonymous) form.elements.anonymous.checked = post.anonymous;
        }
    }

    function discuss(post,comment) {
        const parent = post.comments.find(c => c.id === Number(comment));
        const title = parent ? 'Reply to ' + escape(parent.name) : 'Add a comment';
        const anonymous = post.anonymous && post.own;
        promptUser(title, `<strong>${escape(post.title)}</strong>
            <label>Message<textarea name="message" rows="4" maxlength="1600" required autofocus></textarea></label>
            <small>Posting as ${anonymous ? 'Anonymous Intern' : escape(name)}</small>`,parent ? 'Send reply' : 'Post comment',data => {
            if (parent) data.set('parent',parent.id);
            return [`posts/${post.id}/comment/`,data,() => {
                expanded.add(post.id);
                notify(parent ? 'Reply posted.' : 'Comment posted.');
                requestAnimationFrame(() => document.querySelector('#post-' + post.id + ' .wall-comment:last-child')?.scrollIntoView({block:'nearest'}));
            }];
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
            const decision = data.get('decision') || (action === 'pin' && p.pinned ? 'unpin' : action);
            const own = ['report','delete'].includes(decision);
            if (!own) data.set('action',decision);
            return [`posts/${p.id}/${own ? decision : 'moderate'}/`,data,() => notify((actions[decision]?.[1] || result) + '.')];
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
        const {action,view,comment} = control.dataset;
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
            case 'comment': case 'reply': discuss(post,comment); break;
            default: moderate(action,post);
        }
    });
    request('data/').then(data => {
        state = data;
        render();
        if (/^#post-\d+$/.test(location.hash)) document.querySelector(location.hash)?.scrollIntoView();
    }).catch(problem => { $('feed').innerHTML = `<p class="wall-empty" role="alert">${escape(problem.message)}</p>`; });
})();
