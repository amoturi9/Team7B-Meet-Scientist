"""Integration tests use a temporary database, never your real accounts."""
import http.cookiejar, json, pathlib, sqlite3, subprocess, tempfile, time, urllib.request, urllib.parse, urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1]
jar=http.cookiejar.CookieJar()
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
def request(path, data=None, status=200, custom=True, browser=client, account_id=None):
    headers={'X-Requested-With':'MeetScientist'} if custom else {}
    if account_id is not None:
        headers['X-Profile-Account'] = account_id
    req=urllib.request.Request('http://localhost:8080'+path,data=urllib.parse.urlencode(data).encode() if data is not None else None,headers=headers)
    try: r=browser.open(req)
    except urllib.error.HTTPError as e: r=e
    body=r.read().decode(); assert r.status==status,(path,r.status,body)
    return body,r.headers

def check_profiles(teacher, legacy_bio):
    path = '/api/profile'
    guest = urllib.request.build_opener()
    request(path, status=401, browser=guest)
    request(path, {'bio': 'guest'}, status=401, browser=guest)
    request(path, {'bio': 'missing header'}, status=403, custom=False)

    def profile(browser=client):
        return json.loads(request(path, browser=browser)[0])

    def save(fields, account_id, status=200, browser=client):
        return request(path, fields, status=status, browser=browser, account_id=account_id)[0]

    teacher_id = profile()['accountId']
    initial = {
        'accountId': teacher_id,
        'bio': legacy_bio, 'name': teacher['name'], 'email': teacher['email'].lower(),
        'profileType': 'basic', 'city': '', 'state': '',
    }
    assert profile() == initial
    basic = {'city': 'Denton', 'state': 'Texas'}
    request(path, basic, status=400)
    assert json.loads(save(basic, teacher_id)) == dict(initial, **basic)
    assert json.loads(save({'bio': 'é' * 500}, teacher_id)) == {'bio': 'é' * 500}
    assert profile()['city'] == 'Denton'
    for invalid in (
        {'bio': 'x' * 501}, {'bio': 'forged', 'user_id': '2'},
        {'city': 'Denton'}, dict(basic, credentials='PhD'),
        [('bio', 'duplicate'), ('bio', 'duplicate')],
    ):
        save(invalid, teacher_id, status=400)
    request(path + '?state=Texas', {'city': 'Denton'}, status=400, account_id=teacher_id)

    academic_client = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    academic = dict(teacher, name='Test Scientist', email='scientist@example.com', role='scientist')
    request('/api/signup', academic, 201, browser=academic_client)
    request('/api/login', academic, browser=academic_client)
    academic_id = profile(academic_client)['accountId']
    assert academic_id != teacher_id
    academic_initial = {
        'accountId': academic_id,
        'bio': '', 'name': academic['name'], 'email': academic['email'],
        'profileType': 'academic', 'city': '', 'state': '', 'fieldOfStudy': '', 'credentials': '',
    }
    assert profile(academic_client) == academic_initial
    save({'bio': 'stale draft'}, teacher_id, status=409, browser=academic_client)
    assert profile(academic_client) == academic_initial
    for invalid in (basic, dict(basic, fieldOfStudy='Physics', credentials=' ')):
        save(invalid, academic_id, status=400, browser=academic_client)
    details = dict(basic, fieldOfStudy='Physics', credentials='PhD', bio='Academic biography')
    saved = json.loads(save(details, academic_id, browser=academic_client))
    assert saved == profile(academic_client)
    assert all(saved[field] == value for field, value in details.items())
    assert profile()['bio'] == 'é' * 500
    save({'bio': ''}, academic_id, browser=academic_client)
    assert profile(academic_client) == dict(saved, bio='')
    unicode_details = {
        'city': '界' * 100, 'state': '界' * 100, 'fieldOfStudy': '界' * 100,
        'credentials': '界' * 500, 'bio': '界' * 500,
    }
    assert len(urllib.parse.urlencode(unicode_details)) > 8192
    assert json.loads(save(unicode_details, academic_id, browser=academic_client)) == dict(saved, **unicode_details)
    save(dict(unicode_details, bio='界' * 501), academic_id, status=400, browser=academic_client)
    save({'bio': 'x' * 12288}, academic_id, status=413, browser=academic_client)
    request('/api/login', {'email': academic['email'], 'password': 'x' * 8200}, status=413)
    print('PASS: profile migration, Basic and Academic validation, biography compatibility, and account isolation')

with tempfile.TemporaryDirectory() as tmp:
    pathlib.Path(tmp,'frontend').symlink_to(ROOT/'frontend',target_is_directory=True)
    def start():
        p=subprocess.Popen([str(ROOT/'build/server')],cwd=tmp,stdout=subprocess.DEVNULL)
        for _ in range(100):
            if p.poll() is not None: raise RuntimeError('Test server could not start; stop other servers on port 8080 first')
            try: request('/api/health'); return p
            except OSError: time.sleep(.05)
        raise RuntimeError('Server did not start')
    p=start()
    try:
        for path in ['/','/signup.html','/login.html','/account.html','/auth.js','/auth.css']: request(path)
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
        stored=db.execute('SELECT password_hash FROM users').fetchone()[0]
        assert stored.startswith('$argon2id$') and stored!=account['password']
        assert db.execute('SELECT token_hash FROM sessions').fetchone()[0]!=old_cookie
        p.terminate();p.wait()
        # Recreate the Task 2A table with a saved biography before exercising startup migration.
        legacy_bio = 'Biography saved before the upgrade'
        db.executescript(
            'DROP TABLE profiles;'
            "CREATE TABLE profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id),bio TEXT NOT NULL DEFAULT '');"
        )
        db.execute('INSERT INTO profiles(user_id,bio) SELECT id,? FROM users', (legacy_bio,))
        db.commit()
        p=start()
        assert json.loads(request('/api/me')[0])['email']=='teacher@example.com'
        check_profiles(account, legacy_bio)
        p.terminate();p.wait();p=start()
        assert json.loads(request('/api/profile')[0])['city'] == 'Denton'
        assert json.loads(request('/api/profile')[0])['bio'] == 'é' * 500
        request('/api/logout',{})
        request('/api/me',status=401)
        request('/api/profile',status=401)
        req=urllib.request.Request('http://localhost:8080/api/me',headers={'Cookie':'session='+old_cookie})
        try: urllib.request.urlopen(req); raise AssertionError('Logged out session remained valid')
        except urllib.error.HTTPError as e: assert e.code==401
        request('/api/login',account)
        account_id = json.loads(request('/api/profile')[0])['accountId']
        db.execute('ALTER TABLE profiles RENAME TO unavailable_profiles')
        db.commit()
        request('/api/profile',status=500)
        request('/api/profile',{'bio':'database error'},status=500,account_id=account_id)
        db.execute('ALTER TABLE unavailable_profiles RENAME TO profiles')
        db.execute('UPDATE sessions SET expires=0');db.commit()
        request('/api/me',status=401)
        request('/api/profile',{'bio':'expired'},status=401)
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
    finally:
        p.terminate();p.wait()
