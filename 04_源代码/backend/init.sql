-- ============================================================
-- CodeJudge 编程刷题平台 数据库初始化脚本
-- 数据库：codejudge
-- ============================================================

DROP DATABASE IF EXISTS codejudge;
CREATE DATABASE codejudge
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE codejudge;

-- ============================================================
-- 1. 用户表
-- ============================================================
CREATE TABLE `user` (
    id          INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    username    VARCHAR(50)  NOT NULL COMMENT '用户名',
    password    VARCHAR(100) NOT NULL COMMENT '密码',
    nickname    VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '昵称',
    avatar      VARCHAR(20)  NOT NULL DEFAULT '😀' COMMENT '头像emoji',
    bio         VARCHAR(200) NOT NULL DEFAULT '' COMMENT '个性签名',
    role        VARCHAR(20)  NOT NULL DEFAULT 'user' COMMENT '角色 user/admin',
    status      TINYINT      NOT NULL DEFAULT 1 COMMENT '1正常 0禁用',
    solved_count INT         NOT NULL DEFAULT 0 COMMENT '已解决题目数',
    submit_count INT         NOT NULL DEFAULT 0 COMMENT '总提交数',
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间',
    UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

INSERT INTO `user` (id, username, password, nickname, avatar, bio, role, solved_count, submit_count) VALUES
(1, 'admin',    'admin123', '管理员',   '👨‍💻', '平台管理员',        'admin', 0, 0),
(2, 'coder01',  '123456',   '代码狂人', '🚀',  '热爱算法的程序员',   'user',  8, 15),
(3, 'coder02',  '123456',   '算法小白', '🌱',  '正在努力刷题中',     'user',  3, 9),
(4, 'coder03',  '123456',   'AK选手',   '🏆',  '目标：AK所有比赛',   'user',  12, 18);


-- ============================================================
-- 2. 标签表
-- ============================================================
CREATE TABLE tag (
    id    INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    name  VARCHAR(30) NOT NULL COMMENT '标签名',
    color VARCHAR(20) NOT NULL DEFAULT '#b45309' COMMENT '颜色',
    UNIQUE KEY uk_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='标签表';

INSERT INTO tag (id, name, color) VALUES
(1, '数组', '#b45309'),
(2, '字符串', '#c96a13'),
(3, '哈希表', '#15803d'),
(4, '数学', '#7e22ce'),
(5, '动态规划', '#b91c1c'),
(6, '双指针', '#0369a1'),
(7, '排序', '#a16207'),
(8, '递归', '#be185d');


-- ============================================================
-- 3. 题目表
-- ============================================================
CREATE TABLE problem (
    id            INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    title         VARCHAR(200) NOT NULL COMMENT '题目标题',
    difficulty    VARCHAR(10)  NOT NULL DEFAULT '简单' COMMENT '难度 简单/中等/困难',
    content       LONGTEXT     NOT NULL COMMENT '题目描述（Markdown）',
    input_format  VARCHAR(500) NOT NULL DEFAULT '' COMMENT '输入格式',
    output_format VARCHAR(500) NOT NULL DEFAULT '' COMMENT '输出格式',
    sample_input  TEXT         COMMENT '样例输入',
    sample_output TEXT         COMMENT '样例输出',
    hint          VARCHAR(1000) NOT NULL DEFAULT '' COMMENT '提示',
    time_limit    INT          NOT NULL DEFAULT 3000 COMMENT '时间限制(ms)',
    memory_limit  INT          NOT NULL DEFAULT 256 COMMENT '内存限制(MB)',
    tags          VARCHAR(200) NOT NULL DEFAULT '' COMMENT '标签，逗号分隔',
    submit_count  INT          NOT NULL DEFAULT 0 COMMENT '提交次数',
    accept_count  INT          NOT NULL DEFAULT 0 COMMENT '通过次数',
    status        TINYINT      NOT NULL DEFAULT 1 COMMENT '1公开 0隐藏',
    create_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题目表';

-- ============================================================
-- 4. 测试用例表
-- ============================================================
CREATE TABLE testcase (
    id         INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    problem_id INT          NOT NULL COMMENT '题目ID',
    input_data TEXT         NOT NULL COMMENT '输入数据',
    expected   TEXT         NOT NULL COMMENT '期望输出',
    is_sample  TINYINT      NOT NULL DEFAULT 0 COMMENT '是否样例 1是',
    sort_order INT          NOT NULL DEFAULT 0 COMMENT '顺序',
    KEY idx_problem (problem_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试用例表';

-- ============================================================
-- 5. 提交记录表
-- ============================================================
CREATE TABLE submission (
    id          INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    user_id     INT          NOT NULL COMMENT '用户ID',
    problem_id  INT          NOT NULL COMMENT '题目ID',
    code        LONGTEXT     NOT NULL COMMENT '提交的代码',
    language    VARCHAR(20)  NOT NULL DEFAULT 'python' COMMENT '语言',
    status      VARCHAR(20)  NOT NULL COMMENT '判定结果 AC/WA/TLE/RE/CE',
    error_msg   VARCHAR(1000) NOT NULL DEFAULT '' COMMENT '错误信息',
    pass_count  INT          NOT NULL DEFAULT 0 COMMENT '通过用例数',
    total_count INT          NOT NULL DEFAULT 0 COMMENT '总用例数',
    runtime     INT          NOT NULL DEFAULT 0 COMMENT '运行耗时(ms)',
    memory      INT          NOT NULL DEFAULT 0 COMMENT '内存(KB)',
    ai_review   TEXT         COMMENT 'AI代码点评（通过后生成）',
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交时间',
    KEY idx_user (user_id),
    KEY idx_problem (problem_id),
    KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='提交记录表';

-- ============================================================
-- 6. 题解表（博客式）
-- ============================================================
CREATE TABLE solution (
    id          INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    problem_id  INT          NOT NULL COMMENT '题目ID',
    user_id     INT          NOT NULL COMMENT '作者ID',
    title       VARCHAR(200) NOT NULL COMMENT '标题',
    content     LONGTEXT     NOT NULL COMMENT '正文（Markdown）',
    code        LONGTEXT     COMMENT '参考代码',
    language    VARCHAR(20)  NOT NULL DEFAULT 'python' COMMENT '语言',
    view_count  INT          NOT NULL DEFAULT 0 COMMENT '浏览量',
    like_count  INT          NOT NULL DEFAULT 0 COMMENT '点赞数',
    status      TINYINT      NOT NULL DEFAULT 1 COMMENT '1发布',
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    KEY idx_problem (problem_id),
    KEY idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题解表';

-- ============================================================
-- 7. 题解点赞表
-- ============================================================
CREATE TABLE solution_like (
    id          INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    solution_id INT      NOT NULL COMMENT '题解ID',
    user_id     INT      NOT NULL COMMENT '用户ID',
    create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '点赞时间',
    UNIQUE KEY uk_sol_user (solution_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题解点赞表';

-- ============================================================
-- 8. 题解评论表
-- ============================================================
CREATE TABLE solution_comment (
    id          INT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    solution_id INT           NOT NULL COMMENT '题解ID',
    user_id     INT           NOT NULL COMMENT '评论者ID',
    content     VARCHAR(1000) NOT NULL COMMENT '评论内容',
    create_time DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '评论时间',
    KEY idx_solution (solution_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题解评论表';

-- ============================================================
-- 9. AI 调用记录表
-- ============================================================
CREATE TABLE ai_log (
    id          BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键',
    user_id     INT          NOT NULL COMMENT '用户ID',
    problem_id  INT          NOT NULL DEFAULT 0 COMMENT '题目ID',
    action      VARCHAR(20)  NOT NULL COMMENT '动作 explain讲解 debug调试 review点评',
    input_text  TEXT         COMMENT '输入',
    output_text TEXT         COMMENT '输出',
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '调用时间',
    KEY idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI调用记录表';

-- ============================================================
-- 初始题目数据（12 道）
-- ============================================================
INSERT INTO problem (id, title, difficulty, content, input_format, output_format, sample_input, sample_output, hint, tags, submit_count, accept_count) VALUES
(1, '两数之和', '简单',
'给定一个整数数组 `nums` 和一个目标值 `target`，请你在该数组中找出和为目标值的那两个整数，并返回它们的数组下标。

你可以假设每种输入只会对应一个答案。

**样例说明**：nums = [2, 7, 11, 15], target = 9，因为 nums[0] + nums[1] = 2 + 7 = 9，所以返回 [0, 1]。',
'第一行：以空格分隔的整数数组
第二行：目标值 target',
'输出两个下标，以空格分隔（小的在前）',
'2 7 11 15
9',
'0 1',
'可以用暴力枚举，也可以用哈希表优化到 O(n)',
'数组,哈希表', 45, 38),

(2, '回文数判断', '简单',
'给你一个整数 `x`，如果 `x` 是一个回文整数，返回 `True`，否则返回 `False`。

回文数是指正序（从左向右）和倒序（从右向左）读都是一样的整数。

**例如**：121 是回文数，123 不是。',
'一个整数 x',
'输出 True 或 False',
'121',
'True',
'负数一定不是回文数',
'数学', 62, 55),

(3, '斐波那契数列', '简单',
'斐波那契数通常用 `F(n)` 表示，形成的序列称为斐波那契数列。

该数列由 0 和 1 开始，后面的每一项数字都是前面两项数字的和：

F(0) = 0, F(1) = 1
F(n) = F(n-1) + F(n-2)，其中 n > 1

给定 `n`，请计算 `F(n)`。',
'一个整数 n（0 <= n <= 30）',
'输出 F(n) 的值',
'10',
'55',
'递归会超时，试试迭代或记忆化',
'数学,递归,动态规划', 88, 72),

(4, '字符串反转', '简单',
'给定一个字符串，将其反转后输出。

**例如**：输入 `hello`，输出 `olleh`。',
'一个字符串（不含空格）',
'反转后的字符串',
'hello',
'olleh',
'Python 可以用切片 s[::-1]',
'字符串', 95, 90),

(5, '最大子数组和', '中等',
'给你一个整数数组 `nums`，请你找出一个具有最大和的连续子数组（子数组最少包含一个元素），返回其最大和。

**例如**：nums = [-2,1,-3,4,-1,2,1,-5,4]，连续子数组 [4,-1,2,1] 的和最大，为 6。',
'以空格分隔的整数数组',
'输出最大子数组和',
'-2 1 -3 4 -1 2 1 -5 4',
'6',
'经典的 Kadane 算法，O(n) 复杂度',
'数组,动态规划', 56, 34),

(6, '有效的括号', '中等',
'给定一个只包括 `(`、`)`、`{`、`}`、`[`、`]` 的字符串，判断字符串是否有效。

有效字符串需满足：
1. 左括号必须用相同类型的右括号闭合
2. 左括号必须以正确的顺序闭合',
'一个括号字符串',
'输出 True 或 False',
'()[]{}',
'True',
'使用栈来解决',
'字符串', 41, 25),

(7, '合并两个有序数组', '中等',
'给你两个按非递减顺序排列的数组 `nums1` 和 `nums2`，另有两个整数 `m` 和 `n`，分别表示 `nums1` 和 `nums2` 中的元素数目。

请合并 `nums2` 到 `nums1` 中，使合并后的数组同样按非递减顺序排列。',
'第一行：nums1（长度 m+n，后 n 个为 0 占位）
第二行：m
第三行：nums2（长度 n）
第四行：n',
'输出合并后的数组',
'1 2 3 0 0 0
3
2 5 6
3',
'1 2 2 3 5 6',
'可以使用双指针从后往前合并',
'数组,双指针,排序', 33, 21),

(8, '最长公共前缀', '中等',
'编写一个函数来查找字符串数组中的最长公共前缀。

如果不存在公共前缀，返回空字符串 `""`。

**例如**：["flower","flow","flight"] 的最长公共前缀是 "fl"',
'第一行：n，字符串数量
接下来 n 行：n 个字符串',
'输出最长公共前缀',
'3
flower
flow
flight',
'fl',
'可以纵向扫描，逐位比较',
'字符串', 38, 26),

(9, '爬楼梯', '中等',
'假设你正在爬楼梯。需要 `n` 阶你才能到达楼顶。

每次你可以爬 1 或 2 个台阶。你有多少种不同的方法可以爬到楼顶呢？

**例如**：n = 3，有 3 种方法：
1. 1 阶 + 1 阶 + 1 阶
2. 1 阶 + 2 阶
3. 2 阶 + 1 阶',
'一个整数 n（1 <= n <= 45）',
'输出爬楼梯的方法数',
'3',
'3',
'就是斐波那契数列的变形',
'数学,动态规划', 47, 35),

(10, '无重复字符的最长子串', '困难',
'给定一个字符串 `s`，请你找出其中不含有重复字符的最长子串的长度。

**例如**：s = "abcabcbb"，最长无重复子串是 "abc"，所以返回 3。',
'一个字符串',
'输出最长无重复子串的长度',
'abcabcbb',
'3',
'滑动窗口 + 哈希表',
'字符串,哈希表,双指针', 29, 12),

(11, '三数之和', '困难',
'给你一个整数数组 `nums`，判断是否存在三元组 `[nums[i], nums[j], nums[k]]` 满足 `i != j`、`i != k` 且 `j != k`，同时还满足 `nums[i] + nums[j] + nums[k] == 0`。

请你返回所有和为 0 且不重复的三元组。',
'以空格分隔的整数数组',
'输出三数之和为 0 的组数',
'-1 0 1 2 -1 -4',
'2',
'先排序，再用双指针',
'数组,双指针,排序', 23, 8),

(12, '打家劫舍', '困难',
'你是一个专业的小偷，计划偷窃沿街的房屋。每间房内都藏有一定的现金，影响你偷窃的唯一制约因素就是相邻的房屋装有相互连通的防盗系统，如果两间相邻的房屋在同一晚上被小偷闯入，系统会自动报警。

给定一个代表每个房屋存放金额的非负整数数组，计算你不触动警报装置的情况下，一夜之内能够偷窃到的最高金额。',
'以空格分隔的非负整数数组',
'输出能偷到的最高金额',
'1 2 3 1',
'4',
'经典动态规划：dp[i] = max(dp[i-1], dp[i-2] + nums[i])',
'动态规划', 31, 18);


-- ============================================================
-- 测试用例
-- ============================================================
INSERT INTO testcase (problem_id, input_data, expected, is_sample, sort_order) VALUES
-- 题1 两数之和
(1, '2 7 11 15\n9', '0 1', 1, 1),
(1, '3 2 4\n6', '1 2', 0, 2),
(1, '3 3\n6', '0 1', 0, 3),
-- 题2 回文数
(2, '121', 'True', 1, 1),
(2, '123', 'False', 0, 2),
(2, '0', 'True', 0, 3),
(2, '-121', 'False', 0, 4),
-- 题3 斐波那契
(3, '10', '55', 1, 1),
(3, '0', '0', 0, 2),
(3, '1', '1', 0, 3),
(3, '20', '6765', 0, 4),
-- 题4 字符串反转
(4, 'hello', 'olleh', 1, 1),
(4, 'abc', 'cba', 0, 2),
(4, 'x', 'x', 0, 3),
-- 题5 最大子数组和
(5, '-2 1 -3 4 -1 2 1 -5 4', '6', 1, 1),
(5, '1', '1', 0, 2),
(5, '5 4 -1 7 8', '23', 0, 3),
-- 题6 有效括号
(6, '()[]{}', 'True', 1, 1),
(6, '(]', 'False', 0, 2),
(6, '([)]', 'False', 0, 3),
-- 题7 合并数组
(7, '1 2 3 0 0 0\n3\n2 5 6\n3', '1 2 2 3 5 6', 1, 1),
(7, '0\n0\n1\n1', '1', 0, 2),
-- 题8 最长公共前缀
(8, '3\nflower\nflow\nflight', 'fl', 1, 1),
(8, '2\nabc\ndef', '', 0, 2),
-- 题9 爬楼梯
(9, '3', '3', 1, 1),
(9, '1', '1', 0, 2),
(9, '5', '8', 0, 3),
-- 题10 最长无重复子串
(10, 'abcabcbb', '3', 1, 1),
(10, 'bbbbb', '1', 0, 2),
(10, 'pwwkew', '3', 0, 3),
-- 题11 三数之和
(11, '-1 0 1 2 -1 -4', '2', 1, 1),
(11, '0 0 0 0', '1', 0, 2),
-- 题12 打家劫舍
(12, '1 2 3 1', '4', 1, 1),
(12, '2 7 9 3 1', '12', 0, 2);


-- ============================================================
-- 初始题解
-- ============================================================
INSERT INTO solution (problem_id, user_id, title, content, code, language, view_count, like_count) VALUES
(1, 2, '两数之和：哈希表 O(n) 解法详解',
'## 思路

暴力解法是两层循环，时间复杂度 O(n²)。更优的做法是用哈希表。

遍历数组时，对于每个元素 `nums[i]`，我们检查 `target - nums[i]` 是否已经在哈希表中：

- **在** → 找到了答案
- **不在** → 把 `nums[i]` 和下标 `i` 存入哈希表

## 复杂度

- 时间 O(n)：只需遍历一次
- 空间 O(n)：哈希表最多存 n 个元素

## 关键点

一定要**先查表再存表**，否则遇到 `[3,3]` 这种会返回同一个下标。',
'def two_sum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        need = target - num
        if need in seen:
            return [seen[need], i]
        seen[num] = i
    return []

# 读入
nums = list(map(int, input().split()))
target = int(input())
print(*two_sum(nums, target))',
'python', 156, 28),

(3, 3, '斐波那契：从递归到迭代的优化之路',
'## 三种解法对比

### 1. 暴力递归（超时）

```python
def f(n):
    if n <= 1:
        return n
    return f(n-1) + f(n-2)
```

时间复杂度 O(2ⁿ)，n=30 时已经算不动了。

### 2. 记忆化搜索

加个数组缓存结果，复杂度降到 O(n)。

### 3. 迭代（最优）

只需要两个变量滚动更新，空间 O(1)。',
'def fib(n):
    if n <= 1:
        return n
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b

n = int(input())
print(fib(n))',
'python', 203, 41);


-- 更新题目提交数据
UPDATE problem SET submit_count = (
    SELECT COUNT(*) FROM submission WHERE problem_id = problem.id
);

SELECT '初始化完成' AS result;
SELECT COUNT(*) AS 用户 FROM `user`;
SELECT COUNT(*) AS 题目 FROM problem;
SELECT COUNT(*) AS 测试用例 FROM testcase;
SELECT COUNT(*) AS 题解 FROM solution;
SELECT difficulty AS 难度, COUNT(*) AS 数量 FROM problem GROUP BY difficulty;
