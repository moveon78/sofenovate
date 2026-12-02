import json
from datetime import datetime

from database import Question


QUESTION_CATEGORIES = ["Python", "数学", "英语", "物理", "化学", "数据结构"]
TARGET_EXTENDED_COUNT_PER_CATEGORY = 100
SUBJECT_SPECIALIZATIONS = {
    "Python": ["Python基础", "函数与面向对象", "数据处理", "Web开发", "自动化脚本"],
    "数学": ["高等数学", "线性代数", "概率统计", "函数与方程", "离散数学"],
    "英语": ["基础语法", "词汇与搭配", "阅读理解", "写作表达", "翻译应用"],
    "物理": ["力学", "运动学", "电学", "热学", "光学"],
    "化学": ["无机化学", "有机化学", "化学平衡", "氧化还原", "实验基础"],
    "数据结构": ["线性结构", "树与图", "查找排序", "算法设计", "复杂度分析"],
}


def _choice(title, content, subject, options, answer, explanation, difficulty="medium", category=None):
    return Question(
        title=title,
        content=content,
        question_type="single_choice",
        difficulty=difficulty,
        subject=subject,
        category=category,
        options=json.dumps(options, ensure_ascii=False),
        correct_answer=answer,
        explanation=explanation,
        created_at=datetime.utcnow(),
    )


def _blank(title, content, subject, answer, explanation, difficulty="easy", category=None):
    return Question(
        title=title,
        content=content,
        question_type="fill_blank",
        difficulty=difficulty,
        subject=subject,
        category=category,
        options=None,
        correct_answer=str(answer),
        explanation=explanation,
        created_at=datetime.utcnow(),
    )


def _difficulty(index):
    return ["easy", "medium", "hard"][index % 3]


def _specialization(subject, index):
    choices = SUBJECT_SPECIALIZATIONS.get(subject, ["通用专题"])
    return choices[index % len(choices)]


def _python_questions():
    concepts = [
        "列表追加", "字典取值", "集合去重", "字符串切片", "异常捕获", "上下文管理器", "生成器",
        "装饰器", "类与对象", "继承", "模块导入", "列表推导式", "lambda表达式", "排序",
        "文件读取", "JSON解析", "函数参数", "作用域", "迭代器", "包管理",
    ]
    questions = []
    for i in range(TARGET_EXTENDED_COUNT_PER_CATEGORY):
        n = i + 1
        concept = concepts[i % len(concepts)]
        title = f"Python扩展{n:03d}：{concept}"
        difficulty = _difficulty(i)
        category = _specialization("Python", i)
        mode = i % 5
        if mode == 0:
            value = 3 + (i % 7)
            questions.append(_choice(
                title,
                f"列表 nums=[1, 2, {value}]，如果要在末尾追加一个元素，应该使用哪个方法？",
                "Python",
                ["A. nums.add(x)", "B. nums.append(x)", "C. nums.push(x)", "D. nums.put(x)"],
                "B",
                "Python列表在末尾添加单个元素使用 append()；add()常用于集合。",
                difficulty,
                category,
            ))
        elif mode == 1:
            key = f"k{i % 9}"
            questions.append(_choice(
                title,
                f"字典 data={{'{key}': {n}}}，为了在键不存在时返回默认值0，应使用哪种写法？",
                "Python",
                [f"A. data.get('{key}', 0)", f"B. data[{key}]", "C. data.default(0)", "D. data.find(0)"],
                "A",
                "dict.get(key, default)可以在键不存在时返回指定默认值，避免KeyError。",
                difficulty,
                category,
            ))
        elif mode == 2:
            questions.append(_blank(
                title,
                f"表达式 len(set([{i % 4}, {i % 4}, {(i + 1) % 4}])) 的结果是多少？",
                "Python",
                2 if i % 4 != (i + 1) % 4 else 1,
                "set会去除重复元素，len统计去重后的元素数量。",
                difficulty,
                category,
            ))
        elif mode == 3:
            questions.append(_choice(
                title,
                "下列哪项最准确描述生成器(generator)的特点？",
                "Python",
                ["A. 一次性把所有结果放入列表", "B. 使用yield按需产生值", "C. 只能保存字符串", "D. 不能用于for循环"],
                "B",
                "生成器通过yield暂停和恢复执行，适合惰性计算和节省内存。",
                difficulty,
                category,
            ))
        else:
            questions.append(_choice(
                title,
                "with open(...) as f 这种写法的主要优点是什么？",
                "Python",
                ["A. 自动管理资源释放", "B. 让文件只能读取一行", "C. 禁止异常发生", "D. 自动加密文件内容"],
                "A",
                "上下文管理器会在退出with代码块时自动调用__exit__，常用于关闭文件等资源。",
                difficulty,
                category,
            ))
    return questions


def _math_questions():
    questions = []
    for i in range(TARGET_EXTENDED_COUNT_PER_CATEGORY):
        n = i + 1
        title = f"数学扩展{n:03d}：基础运算与函数"
        difficulty = _difficulty(i)
        category = _specialization("数学", i)
        mode = i % 5
        if mode == 0:
            a = 2 + i % 8
            x = 1 + i % 9
            b = 3 + i % 11
            c = a * x + b
            questions.append(_blank(
                title,
                f"解一元一次方程：{a}x + {b} = {c}，x = ?",
                "数学",
                x,
                f"移项得 {a}x={c - b}，所以 x={x}。",
                difficulty,
                category,
            ))
        elif mode == 1:
            k = 1 + i % 6
            power = 2 + i % 4
            questions.append(_choice(
                title,
                f"函数 f(x)={k}x^{power} 的导数是？",
                "数学",
                [
                    f"A. {k * power}x^{power - 1}",
                    f"B. {k}x^{power - 1}",
                    f"C. {power}x^{power}",
                    f"D. {k + power}x^{power - 1}",
                ],
                "A",
                "幂函数求导公式为 (kx^n)'=knx^(n-1)。",
                difficulty,
                category,
            ))
        elif mode == 2:
            a1 = 2 + i % 6
            d = 1 + i % 5
            term = 5 + i % 8
            answer = a1 + (term - 1) * d
            questions.append(_blank(
                title,
                f"等差数列首项为{a1}，公差为{d}，第{term}项是多少？",
                "数学",
                answer,
                f"等差数列通项 a_n=a_1+(n-1)d，因此答案为 {answer}。",
                difficulty,
                category,
            ))
        elif mode == 3:
            total = 6 + i % 8
            choose = 2 + i % 3
            if choose == 2:
                answer = total * (total - 1) // 2
            elif choose == 3:
                answer = total * (total - 1) * (total - 2) // 6
            else:
                answer = total
            questions.append(_blank(
                title,
                f"从{total}个不同元素中任选{choose}个，不考虑顺序，共有多少种选法？",
                "数学",
                answer,
                "这是组合数问题，使用 C(n,k)=n!/(k!(n-k)!)。",
                difficulty,
                category,
            ))
        else:
            r = 2 + i % 5
            area = r * r
            questions.append(_choice(
                title,
                f"半径为{r}的圆，面积可表示为多少？",
                "数学",
                [f"A. {2*r}π", f"B. {area}π", f"C. {r}π", f"D. {area * 2}π"],
                "B",
                "圆面积公式为 S=πr²。",
                difficulty,
                category,
            ))
    return questions


def _english_questions():
    items = [
        ("I ___ breakfast at 7 every morning.", ["A. eat", "B. ate", "C. eating", "D. eaten"], "A", "一般现在时表示习惯动作。"),
        ("She ___ to Shanghai last week.", ["A. goes", "B. went", "C. go", "D. going"], "B", "last week提示一般过去时。"),
        ("If I ___ more time, I would join you.", ["A. have", "B. had", "C. has", "D. having"], "B", "虚拟语气中与现在事实相反时从句用过去式。"),
        ("The book ___ cover is blue is mine.", ["A. who", "B. whom", "C. whose", "D. which"], "C", "whose表示所属关系。"),
        ("He is interested ___ science.", ["A. on", "B. at", "C. in", "D. for"], "C", "be interested in 是固定搭配。"),
        ("This is ___ useful tool.", ["A. a", "B. an", "C. the", "D. /"], "A", "useful以辅音音素开头，使用a。"),
        ("Neither Tom nor his friends ___ late.", ["A. is", "B. are", "C. be", "D. was"], "B", "neither...nor遵循就近原则，friends为复数。"),
        ("The problem is too difficult ___ solve quickly.", ["A. to", "B. for", "C. that", "D. with"], "A", "too...to...表示太...而不能...。"),
        ("I look forward to ___ from you.", ["A. hear", "B. heard", "C. hearing", "D. hears"], "C", "look forward to中的to是介词，后接动名词。"),
        ("The meeting has been ___ because of the storm.", ["A. put off", "B. put on", "C. put up", "D. put out"], "A", "put off表示推迟。"),
    ]
    questions = []
    for i in range(TARGET_EXTENDED_COUNT_PER_CATEGORY):
        n = i + 1
        stem, options, answer, explanation = items[i % len(items)]
        questions.append(_choice(
            f"英语扩展{n:03d}：语法与词汇",
            stem,
            "英语",
            options,
            answer,
            explanation,
            _difficulty(i),
            _specialization("英语", i),
        ))
    return questions


def _physics_questions():
    questions = []
    for i in range(TARGET_EXTENDED_COUNT_PER_CATEGORY):
        n = i + 1
        title = f"物理扩展{n:03d}：力电热光基础"
        difficulty = _difficulty(i)
        category = _specialization("物理", i)
        mode = i % 5
        if mode == 0:
            mass = 2 + i % 9
            acc = 1 + i % 6
            force = mass * acc
            questions.append(_blank(
                title,
                f"质量为{mass}kg的物体产生{acc}m/s²的加速度，所受合力是多少N？",
                "物理",
                force,
                "根据牛顿第二定律 F=ma。",
                difficulty,
                category,
            ))
        elif mode == 1:
            voltage = 6 + i % 13
            resistance = 2 + i % 5
            current = voltage / resistance
            questions.append(_choice(
                title,
                f"电阻为{resistance}Ω，电压为{voltage}V，电流最接近多少A？",
                "物理",
                [
                    f"A. {current:.2f}",
                    f"B. {(current + 1):.2f}",
                    f"C. {(current * resistance):.2f}",
                    f"D. {(resistance / voltage):.2f}",
                ],
                "A",
                "欧姆定律 I=U/R。",
                difficulty,
                category,
            ))
        elif mode == 2:
            speed = 3 + i % 8
            time = 4 + i % 7
            distance = speed * time
            questions.append(_blank(
                title,
                f"物体做匀速直线运动，速度为{speed}m/s，运动{time}s，通过的路程是多少m？",
                "物理",
                distance,
                "匀速直线运动路程 s=vt。",
                difficulty,
                category,
            ))
        elif mode == 3:
            mass = 1 + i % 6
            velocity = 2 + i % 7
            energy = int(0.5 * mass * velocity * velocity)
            questions.append(_blank(
                title,
                f"质量{mass}kg的物体速度为{velocity}m/s，动能是多少J？",
                "物理",
                energy,
                "动能公式 E_k=1/2 mv²。",
                difficulty,
                category,
            ))
        else:
            questions.append(_choice(
                title,
                "凸透镜成实像时，物距与焦距通常满足什么关系？",
                "物理",
                ["A. 物距大于一倍焦距", "B. 物距等于0", "C. 物距小于焦距", "D. 与焦距无关"],
                "A",
                "物体在凸透镜一倍焦距以外时可成实像。",
                difficulty,
                category,
            ))
    return questions


def _chemistry_questions():
    elements = [
        ("氢", "H"), ("碳", "C"), ("氧", "O"), ("钠", "Na"), ("镁", "Mg"),
        ("铝", "Al"), ("硫", "S"), ("氯", "Cl"), ("钾", "K"), ("钙", "Ca"),
    ]
    questions = []
    for i in range(TARGET_EXTENDED_COUNT_PER_CATEGORY):
        n = i + 1
        title = f"化学扩展{n:03d}：物质结构与反应"
        difficulty = _difficulty(i)
        category = _specialization("化学", i)
        mode = i % 5
        if mode == 0:
            name, symbol = elements[i % len(elements)]
            questions.append(_blank(
                title,
                f"{name}元素的化学符号是什么？",
                "化学",
                symbol,
                f"{name}元素的标准化学符号是 {symbol}。",
                difficulty,
                category,
            ))
        elif mode == 1:
            ph1 = 1 + i % 5
            ph2 = ph1 + 2
            questions.append(_choice(
                title,
                f"pH={ph1}的溶液中H+浓度是pH={ph2}溶液的多少倍？",
                "化学",
                ["A. 10倍", "B. 100倍", "C. 1000倍", "D. 2倍"],
                "B",
                "pH相差2，氢离子浓度相差10²倍。",
                difficulty,
                category,
            ))
        elif mode == 2:
            mol = 1 + i % 5
            mass = mol * 18
            questions.append(_blank(
                title,
                f"{mol} mol水(H2O)的质量是多少g？",
                "化学",
                mass,
                "水的摩尔质量为18 g/mol，质量=物质的量×摩尔质量。",
                difficulty,
                category,
            ))
        elif mode == 3:
            questions.append(_choice(
                title,
                "下列哪一项属于酸碱中和反应的实质？",
                "化学",
                ["A. H+与OH-结合生成H2O", "B. 金属单质析出", "C. 电子在外电路流动", "D. 分子质量守恒"],
                "A",
                "强酸强碱中和的离子实质是H+ + OH- = H2O。",
                difficulty,
                category,
            ))
        else:
            questions.append(_choice(
                title,
                "在氧化还原反应中，化合价升高的物质通常发生什么过程？",
                "化学",
                ["A. 被氧化", "B. 被还原", "C. 发生沉淀", "D. 只发生溶解"],
                "A",
                "化合价升高表示失电子，物质被氧化。",
                difficulty,
                category,
            ))
    return questions


def _data_structure_questions():
    items = [
        ("数组按下标随机访问的平均时间复杂度是？", ["A. O(1)", "B. O(n)", "C. O(log n)", "D. O(n^2)"], "A", "数组元素地址可由基址和下标直接计算。"),
        ("链表在已知节点后插入新节点的时间复杂度是？", ["A. O(1)", "B. O(n)", "C. O(log n)", "D. O(n log n)"], "A", "已知插入位置时只需修改指针。"),
        ("二分查找要求数据满足什么条件？", ["A. 已排序", "B. 必须是链表", "C. 必须无重复", "D. 必须是字符串"], "A", "二分查找依赖有序性缩小搜索区间。"),
        ("广度优先搜索通常使用哪种数据结构？", ["A. 队列", "B. 栈", "C. 堆", "D. 散列表"], "A", "BFS按层访问，先进先出，使用队列。"),
        ("深度优先搜索递归实现隐含使用哪种数据结构？", ["A. 栈", "B. 队列", "C. 图", "D. 哈希桶"], "A", "递归调用栈保存搜索路径。"),
        ("堆排序的主要辅助数据结构是？", ["A. 二叉堆", "B. 哈希表", "C. 队列", "D. 邻接矩阵"], "A", "堆排序通过维护二叉堆完成选择过程。"),
        ("归并排序的平均时间复杂度是？", ["A. O(n log n)", "B. O(n)", "C. O(log n)", "D. O(n^2)"], "A", "归并排序每层合并O(n)，共有log n层。"),
        ("邻接表存储稀疏图的空间复杂度通常是？", ["A. O(V+E)", "B. O(V^2)", "C. O(E^2)", "D. O(1)"], "A", "邻接表保存顶点表和边表，空间为O(V+E)。"),
        ("动态规划通常用于解决哪类问题？", ["A. 有重叠子问题和最优子结构", "B. 完全随机问题", "C. 只能排序", "D. 只能遍历树"], "A", "动态规划利用子问题结果避免重复计算。"),
        ("哈希表理想情况下查找的平均时间复杂度是？", ["A. O(1)", "B. O(n)", "C. O(log n)", "D. O(n log n)"], "A", "哈希函数将键映射到桶，理想情况下常数时间访问。"),
    ]
    questions = []
    for i in range(TARGET_EXTENDED_COUNT_PER_CATEGORY):
        n = i + 1
        stem, options, answer, explanation = items[i % len(items)]
        questions.append(_choice(
            f"数据结构扩展{n:03d}：结构与算法基础",
            stem,
            "数据结构",
            options,
            answer,
            explanation,
            _difficulty(i),
            _specialization("数据结构", i),
        ))
    return questions


def build_extended_question_bank():
    return {
        "Python": _python_questions(),
        "数学": _math_questions(),
        "英语": _english_questions(),
        "物理": _physics_questions(),
        "化学": _chemistry_questions(),
        "数据结构": _data_structure_questions(),
    }


def certify_seed_questions(db, expected):
    """Only identical built-in exercises can become public when opening a legacy copy."""
    fields = ("title","content","question_type","difficulty","subject","options","correct_answer","explanation")
    signatures = {tuple(getattr(q,k) for k in fields) for q in expected}
    for row in db.query(Question).filter(Question.owner_user_id.is_(None), Question.is_public_seed.is_(False),
                                         Question.source_document_id.is_(None), Question.question_bank_id.is_(None)):
        if (row.type_config or row.answer_config or row.source_topic or row.source_key or row.ai_generated
            or tuple(getattr(row,k) for k in fields) not in signatures):
            continue
        row.is_public_seed = True
    db.commit()


def ensure_extended_question_bank(db):
    """Top up every question category with at least 100 generated extension questions."""
    added = 0
    question_bank = build_extended_question_bank()
    for subject, questions in question_bank.items():
        rows = db.query(Question.title).filter(
            Question.subject == subject,
            Question.title.like(f"{subject}扩展%"),
        ).all()
        existing_titles = {row[0] for row in rows}
        missing = [question for question in questions if question.title not in existing_titles]
        if missing:
            db.add_all(missing)
            added += len(missing)
    if added:
        db.commit()
    certify_seed_questions(db, [q for group in question_bank.values() for q in group])
    return added


def infer_question_category(subject, title="", content=""):
    title = title or ""
    content = content or ""
    text = f"{title} {content}"

    mappings = {
        "Python": [
            ("Web开发", ["flask", "django", "api", "路由", "web"]),
            ("数据处理", ["pandas", "numpy", "json", "csv", "字典", "列表"]),
            ("自动化脚本", ["文件", "脚本", "异常", "with open", "包管理"]),
            ("函数与面向对象", ["函数", "lambda", "类", "__init__", "继承", "装饰器", "闭包"]),
        ],
        "数学": [
            ("概率统计", ["概率", "统计", "组合", "排列"]),
            ("线性代数", ["矩阵", "向量", "行列式"]),
            ("高等数学", ["导数", "积分", "极限"]),
            ("函数与方程", ["方程", "函数", "数列", "对数"]),
        ],
        "英语": [
            ("阅读理解", ["阅读", "短文", "理解"]),
            ("写作表达", ["写作", "表达", "改错"]),
            ("词汇与搭配", ["词汇", "搭配", "短语"]),
            ("基础语法", ["时态", "从句", "语法", "虚拟", "冠词", "介词"]),
        ],
        "物理": [
            ("电学", ["电", "电阻", "电压", "电流"]),
            ("热学", ["热", "温度", "内能"]),
            ("光学", ["透镜", "光", "成像"]),
            ("运动学", ["速度", "路程", "位移", "运动"]),
            ("力学", ["力", "加速度", "牛顿", "动能"]),
        ],
        "化学": [
            ("实验基础", ["实验", "仪器"]),
            ("化学平衡", ["ph", "平衡", "酸碱"]),
            ("氧化还原", ["氧化", "还原", "化合价"]),
            ("有机化学", ["有机", "烃", "醇", "酸"]),
            ("无机化学", ["元素", "离子", "方程式"]),
        ],
        "数据结构": [
            ("树与图", ["树", "图", "bfs", "dfs", "遍历"]),
            ("查找排序", ["查找", "排序", "堆", "归并", "二分"]),
            ("算法设计", ["动态规划", "贪心", "递归"]),
            ("复杂度分析", ["复杂度", "o(", "时间复杂度", "空间复杂度"]),
            ("线性结构", ["数组", "链表", "栈", "队列", "哈希"]),
        ],
    }

    for category, keywords in mappings.get(subject, []):
        if any(keyword.lower() in text.lower() for keyword in keywords):
            return category

    return SUBJECT_SPECIALIZATIONS.get(subject, ["通用专题"])[0]


def backfill_question_categories(db):
    updated = 0
    questions = db.query(Question).filter((Question.category == None) | (Question.category == "")).all()
    for question in questions:
        question.category = infer_question_category(question.subject, question.title, question.content)
        updated += 1
    if updated:
        db.commit()
    return updated
