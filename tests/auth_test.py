"""Integration tests use a temporary database, never your real accounts."""
import http.cookiejar, json, pathlib, sqlite3, subprocess, tempfile, time, urllib.request, urllib.parse, urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1]
jar=http.cookiejar.CookieJar()
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
def request(path, data=None, status=200, custom=True, browser=client, profile_session=None):
    headers={'X-Requested-With':'MeetScientist'} if custom else {}
    if profile_session is not None:
        headers['X-Profile-Session'] = profile_session
    req=urllib.request.Request('http://localhost:8080'+path,data=urllib.parse.urlencode(data).encode() if data is not None else None,headers=headers)
    try: r=browser.open(req)
    except urllib.error.HTTPError as e: r=e
    body=r.read().decode(); assert r.status==status,(path,r.status,body)
    return body,r.headers
with tempfile.TemporaryDirectory() as tmp:
    pathlib.Path(tmp,'frontend').symlink_to(ROOT/'frontend',target_is_directory=True)
    data_dir = pathlib.Path(tmp, 'data')
    data_dir.mkdir()
    legacy_db = sqlite3.connect(data_dir / 'accounts.db')
    legacy_db.executescript('''
        CREATE TABLE users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('teacher','scientist')));
        CREATE TABLE profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id),bio TEXT NOT NULL);
        INSERT INTO users VALUES(1,'Existing User','existing@example.com','fixture-placeholder','teacher');
        INSERT INTO profiles VALUES(1,'Existing biography');
    ''')
    legacy_db.close()
    def start():
        p=subprocess.Popen([str(ROOT/'build/server')],cwd=tmp,stdout=subprocess.DEVNULL)
        for _ in range(100):
            if p.poll() is not None: raise RuntimeError('Test server could not start; stop other servers on port 8080 first')
            try: request('/api/health'); return p
            except OSError: time.sleep(.05)
        raise RuntimeError('Server did not start')
    p=start()
    try:
        for path in ['/','/signup.html','/login.html','/account.html','/auth.js','/auth.css',
                     '/s-create.html','/account2.html','/s-create.js','/account2.js','/profile-editor.js']:
            request(path)
        request('/api/me',status=401)
        account={'name':'Test Teacher','email':'Teacher@Example.com','password':'my test passphrase 123','role':'teacher'}
        request('/api/signup',dict(account,password='short'),400)
        request('/api/signup',dict(account,role='admin'),400)
        request('/api/signup',account,403,custom=False)
        request('/api/signup',account,201)
        request('/api/signup',dict(account,email='teacher@example.com'),409)
        request('/api/login',dict(email=account['email'],password='wrong'),401)
        _,headers=request('/api/login',account)
        assert 'HttpOnly' in headers['Set-Cookie'] and 'SameSite=Strict' in headers['Set-Cookie']
        user=json.loads(request('/api/me')[0]); assert user['name']=='Test Teacher' and user['role']=='teacher'
        request('/api/me',status=401,browser=urllib.request.build_opener())
        old_cookie=next(iter(jar)).value
        db=sqlite3.connect(pathlib.Path(tmp,'data/accounts.db'))
        stored=db.execute('SELECT password_hash FROM users WHERE email=?', ('teacher@example.com',)).fetchone()[0]
        assert stored.startswith('$argon2id$') and stored!=account['password']
        assert db.execute('SELECT token_hash FROM sessions').fetchone()[0]!=old_cookie

        anonymous = urllib.request.build_opener()
        scientist = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        second_account = dict(account, name='Test Scientist', email='scientist@example.com', role='scientist')
        request('/api/signup', second_account, 201, browser=scientist)
        request('/api/login', second_account, browser=scientist)
        request('/api/profile', status=401, browser=anonymous)
        empty_profile, profile_headers = request('/api/profile')
        assert json.loads(empty_profile) == {'role': 'teacher', 'profile': None}
        teacher_session = profile_headers['X-Profile-Session']
        assert teacher_session and teacher_session != old_cookie
        assert json.loads(request('/api/profile', browser=scientist)[0]) == {'role': 'scientist', 'profile': None}
        request('/api/profile', {'bio': 'Anonymous'}, 401, browser=anonymous)
        request('/api/profile', {'bio': 'Teacher biography'}, 403, custom=False)
        teacher_profile = {'bio': 'Teacher biography', 'fullName': 'Test Teacher', 'city': 'Denton',
                           'state': 'TX', 'email': 'teacher-contact@example.com', 'school': 'Local School',
                           'subjects': json.dumps([{'name': 'Biology', 'level': 'Advanced'}]),
                           'goals': json.dumps(['Mentoring'])}
        scientist_profile = {'bio': 'Scientist biography', 'fullName': 'Test Scientist', 'city': 'Dallas',
                             'state': 'TX', 'email': 'scientist-contact@example.com',
                             'studyField': 'Biology', 'credentials': "O'Brien University PhD"}
        request('/api/profile', dict(teacher_profile, city='  '), 400)
        request('/api/profile', dict(teacher_profile, email='invalid'), 400)
        request('/api/profile', dict(scientist_profile, credentials='', role='teacher'), 400, browser=scientist)
        request('/api/profile', dict(scientist_profile, studyField=' '), 400, browser=scientist)
        request('/api/profile', teacher_profile, profile_session=teacher_session)
        request('/api/profile', scientist_profile, browser=scientist)
        request('/api/profile', {'bio': 'Stale editor write'}, 409, browser=scientist,
                profile_session=teacher_session)
        request('/api/profile', {'bio': 'Unauthenticated editor write'}, 401, browser=anonymous,
                profile_session=teacher_session)
        request('/api/profile', {'credentials': ''}, 400, browser=scientist)
        scientist_id = db.execute('SELECT id FROM users WHERE email=?', (second_account['email'],)).fetchone()[0]
        request(f'/api/profile?user_id={scientist_id}',
                {'bio': 'Updated teacher biography', 'city': 'Fort Worth', 'user_id': scientist_id})
        saved_teacher = json.loads(request(f'/api/profile?user_id={scientist_id}')[0])
        assert saved_teacher['role'] == 'teacher'
        assert saved_teacher['profile']['city'] == 'Fort Worth'
        assert saved_teacher['profile']['email'] == teacher_profile['email']
        assert saved_teacher['profile']['subjects'] == teacher_profile['subjects']
        assert saved_teacher['profile']['goals'] == teacher_profile['goals']
        saved_scientist = json.loads(request('/api/profile', browser=scientist)[0])
        assert all(saved_scientist['profile'][field] == value for field, value in scientist_profile.items())
        profiles = [
            ('existing@example.com', 'Existing biography', None, None, None, None, None, None, None),
            ('scientist@example.com', 'Scientist biography', 'Test Scientist', 'Dallas', 'TX',
             'scientist-contact@example.com', 'Biology', "O'Brien University PhD", None),
            ('teacher@example.com', 'Updated teacher biography', 'Test Teacher', 'Fort Worth', 'TX',
             'teacher-contact@example.com', None, None, 'Local School'),
        ]
        profile_query = '''SELECT users.email,bio,fullName,city,state,profiles.email,studyField,credentials,school
                           FROM profiles JOIN users ON users.id=profiles.user_id ORDER BY users.email'''
        assert db.execute(profile_query).fetchall() == profiles

        p.terminate();p.wait();p=start()
        assert json.loads(request('/api/me')[0])['email']=='teacher@example.com'
        assert json.loads(request('/api/profile')[0]) == saved_teacher
        assert db.execute(profile_query).fetchall() == profiles
        request('/api/logout',{})
        request('/api/me',status=401)
        request('/api/profile', status=401)
        request('/api/profile', {'bio': 'Logged-out write'}, 401)
        req=urllib.request.Request('http://localhost:8080/api/me',headers={'Cookie':'session='+old_cookie})
        try: urllib.request.urlopen(req); raise AssertionError('Logged out session remained valid')
        except urllib.error.HTTPError as e: assert e.code==401
        # Reuse the teacher's browser to verify that switching accounts changes the active profile.
        request('/api/login', second_account)
        assert json.loads(request('/api/profile')[0]) == saved_scientist
        request('/api/profile', {'bio': 'Stale teacher tab'}, 409, profile_session=teacher_session)
        request('/api/logout', {})
        request('/api/login',account)
        assert json.loads(request('/api/profile')[0]) == saved_teacher
        request('/api/profile', {'bio': 'Old session write'}, 409, profile_session=teacher_session)
        db.execute('UPDATE sessions SET expires=0');db.commit()
        request('/api/me',status=401)
        request('/api/profile', status=401, browser=scientist)
        request('/api/profile', {'bio': 'Expired-session write'}, 401, browser=scientist)
        assert db.execute(profile_query).fetchall() == profiles
        request('/data/accounts.db',status=404)
        request('/api/login',{'email':"' OR 1=1 --",'password':'wrong'},401)
        for _ in range(30):
            try:
                request('/api/login',{'email':'none@example.com','password':'wrong'},401)
            except AssertionError as e:
                assert '429' in str(e);break
        else: raise AssertionError('Rate limit not enforced')
        db.close()
        print('PASS: signup, validation, duplicate email, password verification, private sessions, restart persistence, logout invalidation, expiry, database privacy, injection rejection, rate limiting, and page delivery')
        print('PASS: profile schema upgrade, full field storage, session-owned updates, isolation, and restart persistence')
        print('PASS: authenticated profile retrieval and server-side account role validation')
        print('PASS: same-browser account switching and stale editor rejection')
    finally:
        p.terminate();p.wait()
