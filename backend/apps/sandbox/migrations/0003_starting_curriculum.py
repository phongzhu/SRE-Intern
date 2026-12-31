"""Store the curriculum and platform link that the Sandbox pages used to keep in each browser."""
from django.db import migrations

LEVELS = {'B': 'beginner', 'I': 'intermediate', 'A': 'advanced'}
# Code, title, description, required knowledge, tools, two concepts, two commands, guideline, reference.
CURRICULUM = [
    ('B1', 'The Linux Shell and Files', 'Find your way through a Linux filesystem and read file metadata.',
     'A terminal session', 'Bash, GNU Coreutils', 'Absolute and relative paths', 'Hidden files and ownership',
     'pwd — show the current directory', 'ls -la — list hidden entries and permissions',
     'Explain where a relative path starts.', 'https://www.gnu.org/software/coreutils/manual/'),
    ('B2', 'Users, Groups and Permissions', 'Interpret who can read, change or execute a file.',
     'File paths and directory listings', 'Linux shell', 'User and group IDs', 'Owner, group and other permission bits',
     'id — display identity and groups', 'stat — inspect file metadata',
     'Compare permissions on a file and a directory.', 'https://www.gnu.org/software/coreutils/manual/'),
    ('B3', 'Processes, Services and Logs', 'Connect running processes to service state and log messages.',
     'User identities and permissions', 'systemd, procps', 'Process IDs and parent processes', 'Service units and journal timestamps',
     'ps -ef — list processes', 'journalctl -u — filter logs by unit',
     'Check the timestamp before interpreting a log entry.', 'https://www.freedesktop.org/software/systemd/man/latest/journalctl.html'),
    ('B4', 'Networking Basics', 'Trace how a client reaches a listening service.',
     'Processes and services', 'iproute2, curl', 'IP addresses and DNS', 'Listening ports and HTTP responses',
     'ip addr — show local addresses', 'ss -lnt — list listening TCP sockets',
     'Distinguish a connection failure from an HTTP error.', 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Overview'),
    ('B5', 'Docker First Steps', 'Distinguish an image from a running container.',
     'Shell navigation and processes', 'Docker CLI', 'Image layers and tags', 'Container lifecycle',
     'docker image ls — list local images', 'docker ps -a — inspect container states',
     'Describe what remains when a container stops.', 'https://docs.docker.com/get-started/'),
    ('B6', 'Ports, Volumes and Your First Image', 'Plan how an application exposes ports and keeps data.',
     'Images and container states', 'Docker CLI, Dockerfile', 'Host and container ports', 'Volume persistence and build context',
     'docker volume ls — list volumes', 'docker port — display published ports',
     'Draw the boundary between host storage and container storage.', 'https://docs.docker.com/engine/storage/volumes/'),
    ('B7', 'Nginx Basics — Serve a Page', 'Relate a browser request to a static file served by Nginx.',
     'HTTP and port mappings', 'Nginx, curl', 'Document roots and index files', 'Server blocks and access logs',
     'nginx -t — check configuration syntax', 'curl -I — read response headers',
     'Separate the requested URI from the filesystem path.', 'https://nginx.org/en/docs/beginners_guide.html'),
    ('I1', 'Docker Networks and DNS', 'Explain how containers discover services on a shared network.',
     'Container ports and DNS records', 'Docker CLI, getent', 'Bridge networks', 'Service names and DNS resolution',
     'docker network ls — list networks', 'getent hosts — look up a hostname',
     'Consider why a service name is preferable to a fixed IP.', 'https://docs.docker.com/engine/network/'),
    ('I2', 'Nginx Reverse Proxy for Four Docker Backends', 'Map a request through a proxy to a pool of four backend services.',
     'Bridge networking and Nginx server blocks', 'Nginx, Docker', 'Upstream groups', 'Round-robin routing and forwarded headers',
     'nginx -t — validate syntax', 'docker compose ps — list service states',
     'Sketch the route through one backend before considering four.', 'https://nginx.org/en/docs/http/ngx_http_upstream_module.html'),
    ('I3', 'Docker Compose', 'Read a multi-service definition and explain its dependencies.',
     'Service names and container storage', 'Docker Compose, YAML', 'Services and shared networks', 'Startup order and readiness',
     'docker compose config --services — show service names', 'docker compose ls — list projects',
     'A started service may still be initializing.', 'https://docs.docker.com/compose/'),
    ('I4', 'Break and Fix', 'Develop a repeatable approach for investigating a service interruption.',
     'Compose projects and logs', 'Docker Compose, curl', 'Symptom isolation', 'Timeline and evidence collection',
     'docker compose logs --tail 20 — read recent events', 'docker compose ps — compare service states',
     'Record what you expect before checking the evidence.', 'https://docs.docker.com/compose/how-tos/'),
    ('I5', 'Shell Scripts and Timers', 'Plan a recurring task with predictable output and error handling.',
     'Bash commands and systemd units', 'Bash, systemd', 'Exit codes and quoting', 'Timer schedules and execution context',
     'bash -n — check shell syntax', 'systemctl list-timers — inspect schedules',
     'Think about the working directory of a scheduled task.', 'https://www.gnu.org/software/bash/manual/'),
    ('A1', 'HTTPS with Nginx', 'Explain how a browser verifies the identity of an HTTPS service.',
     'Nginx configuration and DNS', 'Nginx, OpenSSL', 'TLS handshakes and certificate chains', 'Hostnames and expiration dates',
     'openssl version — check the installed version', 'openssl x509 -help — review certificate inspection options',
     'Use sample certificates and keep private keys out of notes.', 'https://nginx.org/en/docs/http/configuring_https_servers.html'),
    ('A2', 'Nginx in Depth', 'Reason about request routing and resource use under load.',
     'TLS and reverse proxy routing', 'Nginx', 'Location matching and precedence', 'Buffering and timeouts',
     'nginx -V — show compiled features', 'nginx -t — check configuration',
     'Predict which location handles a URI before comparing rules.', 'https://nginx.org/en/docs/http/request_processing.html'),
    ('A3', 'AWS and S3', 'Describe how an application stores objects in a cloud region.',
     'HTTP requests and permissions', 'AWS CLI, Amazon S3', 'Buckets, keys and regions', 'Access policies and versioning',
     'aws --version — check the CLI version', 'aws s3 help — review storage commands',
     'Use only the training account provided by your mentor.', 'https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html'),
    ('A4', 'DynamoDB', 'Choose a key structure based on how an application reads data.',
     'AWS regions and structured records', 'AWS CLI, DynamoDB', 'Partition and sort keys', 'Query patterns and capacity',
     'aws dynamodb help — browse operations', 'aws dynamodb query help — inspect query parameters',
     'Write down common read patterns before choosing keys.', 'https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html'),
    ('A5', 'SQS Queues', 'Follow a message from a producer through a queue to a consumer.',
     'AWS services and asynchronous requests', 'AWS CLI, Amazon SQS', 'Visibility timeout and retries', 'Duplicate delivery and dead-letter queues',
     'aws sqs help — review queue operations', 'aws sqs get-queue-attributes help — inspect attribute options',
     'Consider what happens when a consumer stops mid-task.', 'https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html'),
    ('A6', 'Lambda', 'Identify the inputs, permissions and outputs of an event-driven function.',
     'Queues and JSON events', 'AWS CLI, Lambda, CloudWatch', 'Triggers and execution roles', 'Timeouts, retries and logs',
     'aws lambda help — review function operations', 'aws logs help — browse logging tools',
     'Trace one sample event and consider duplicate delivery.', 'https://docs.aws.amazon.com/lambda/latest/dg/welcome.html'),
    ('A7', 'Capstone', 'Connect routing, storage and event processing in a service design review.',
     'Proxying, storage, queues and functions', 'Nginx, Docker Compose, AWS', 'Service boundaries and failure modes', 'Observability and recovery planning',
     'docker compose config --services — review service inventory', 'aws help — locate service references',
     'Prepare a diagram and a short explanation of one failure scenario.', 'https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html'),
]
PLATFORM = {
    'name': 'eTap Intern Sandbox', 'url': 'https://sre-intern-sandbox.etapinc.com/', 'is_sandbox': True,
    'description': 'Use the external training platform for hands-on practice, exercise checks and results.',
    'instructions': 'Use the sign-in details provided by your mentor. Choose your assigned activity by module code.',
}


def add_curriculum(apps, schema_editor):
    Module = apps.get_model('sandbox', 'LearningModule')
    positions = dict.fromkeys(LEVELS, 0)
    previous = 'Review the internship onboarding guide.'
    for code, title, description, knowledge, tools, first, second, command, other, notes, url in CURRICULUM:
        a, b = first.lower(), second.lower()
        name, other_name = command.split(' —')[0], other.split(' —')[0]
        Module.objects.create(
            code=code, title=title, description=description, knowledge=knowledge, tools=tools, notes=notes,
            level=LEVELS[code[0]], position=positions[code[0]], status='published',
            overview=f'{description} Focus on {a} and {b}.',
            objectives=[f'Explain {a}.', f'Recognize how {b} affect the activity.'],
            prerequisites=[previous], concepts=[first, second], commands=[command, other], resources=[url],
            outline=[f'Review {knowledge.lower()}.', f'Read the reference on {a}.',
                     f'Compare the purposes of {name} and {other_name}.', notes],
            checklist=['I reviewed the prerequisites.', f'I can explain {a}.', f'I know when to use {name}.',
                       f'I checked access to {tools}.'],
            outcomes=f'You can {description[0].lower()}{description[1:]} You can identify when to use {other_name}.',
        )
        positions[code[0]] += 1
        previous = f'{code} · {title}'
    apps.get_model('sandbox', 'TrainingLink').objects.create(**PLATFORM)


class Migration(migrations.Migration):
    dependencies = [('sandbox', '0002_learning')]
    operations = [migrations.RunPython(add_curriculum, migrations.RunPython.noop)]
