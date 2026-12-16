// Dates are relative to the browser's local calendar so demo periods stay usable.
window.reportSamples = (() => {
    const types = {daily:'Daily Report', weekly:'Weekly Activity Report', technical:'Technical Report'};
    const categories = ['Implementation Documentation','Troubleshooting Report','Monitoring and Analysis Report',
        'Security Report','Sandbox Documentation','Research Report','Project Documentation','Other Technical Report'];
    const tasks = ['T-104 · Kiosk availability checks','T-112 · Sandbox learning guides','T-119 · Research service indicators','T-123 · Portal development'];
    function day(offset=0,base=new Date()) {
        const date = new Date(base);
        date.setUTCDate(date.getUTCDate()+offset);
        return date.toISOString().slice(0,10);
    }
    const today = new Date().toLocaleDateString('sv-SE');
    const monday = date => day(-((new Date(date).getUTCDay()+6)%7),date);
    const week = monday(today);
    const roster = [
        ['Bea Cruz','2026-A'],['Paolo Reyes','2026-A'],['Luis Tan','2026-A'],['Sofia Lim','2026-B'],['Marco Garcia','2026-B']
    ].map(([name,batch],i)=>({id:String(i),name,batch,assigned:i<3}));
    const activities = [
        'Reviewed kiosk availability with the shift lead and documented two intermittent connections for handover.',
        'Completed the Docker networking preparation guide and compared service names with container IPs.',
        'Compared latency and error rate charts and summarized the busiest reporting intervals.',
        'Updated the report list layout and tested keyboard navigation on a small screen.',
        'Reviewed the incident handover template and presented a sample timeline to the team.'
    ];
    const titles = ['Portal navigation rollout','Intermittent kiosk connectivity','Weekly latency trends','Access review notes',
        'Docker networking walkthrough','Service indicator comparison','Intern portal milestones','Shift handover guide'];
    function samples(person,index) {
        const rows=[];
        function add(type,start,status,details,feedback='') {
            const end=details.end || start;
            const date=end>today?today:end;
            const history=[];
            if(status!=='Draft') history.push({date,by:person.name,status:'Submitted',
                snapshot:{owner:person.id,type,start,end,files:[],...details}});
            if(feedback || !['Draft','Submitted'].includes(status)) history.push({date,by:'Mia Santos · Mentor',status,feedback});
            rows.push({id:person.id+'-'+rows.length,owner:person.id,type,start,end,status,updated:date,history,files:[],...details});
        }
        for(let i=0;i<9;i++) {
            const date=day(-i,today);
            if([0,6].includes(new Date(date).getUTCDay())) continue;
            add('daily',date,i===0 && !index?'Draft':'Submitted',{
                number:34-i,shift:index%2?'10 AM – 7 PM':'8 AM – 5 PM',hours:8,activities:activities[(i+index)%5],task:tasks[i%4]
            },i===1?'Thanks for listing the follow-up items.':'');
        }
        for(let i=1;i<=4;i++) {
            const start=day(-7*i,week);
            const status=i>1?'Approved':['Needs Revision','Under Review','Submitted','Approved','Submitted'][index%5];
            add('weekly',start,status,{end:day(4,start),company:'eTap Inc.',number:7-i,
                experience:'Working alongside the support team helped me connect shift handovers with incident timelines. I practiced explaining what changed and who would follow up.',
                activities:activities.map((text,n)=>day(n,start)+' · '+text).join('\n')
            },status==='Needs Revision'?'Please add the dates of the kiosk follow-ups and clarify your role in the handover.':status==='Approved'?'Clear activity timeline. Keep documenting the handoff.':'');
        }
        if(index===1 || index===3) add('weekly',week,'Submitted',{end:day(4,week),company:'eTap Inc.',number:7,
            experience:'I helped the team review the new training guides and prepared a short walkthrough.',activities:activities[1]});
        for(let i=0;i<4;i++) {
            const c=(index*2+i)%categories.length;
            const status=['Submitted','Under Review','Approved','Needs Revision'][i];
            const upload=i===2;
            add('technical',day(-i*3,today),status,{title:titles[c],category:categories[c],upload,
                ...(upload ? {description:'A short analysis of the team’s findings, including charts and follow-up notes.',files:[titles[c]+'.pdf']} :
                {objective:'Document the current process for '+titles[c].toLowerCase()+'.',method:'Compared the team checklist with sample records and reviewed exceptions with my mentor.',
                    problems:'Two entries had no handover note.',results:'The review identified a gap in how follow-up owners are recorded.',
                    conclusion:'Include an owner and review date in the next handover.'})
            },i===3?'Please identify the records used and include a concrete example.':'');
        }
        return rows;
    }
    return {types,categories,tasks,day,today,monday,week,samples,seed:()=>({people:roster,rows:roster.flatMap(samples)})};
})();
